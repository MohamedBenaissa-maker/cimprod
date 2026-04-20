from datetime import datetime
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CimprodShiftEvent(models.Model):
    _name = 'cimprod.shift.event'
    _description = 'Événement de Poste (Arrêt / Démarrage / En Service / …)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start'

    # ── Core ─────────────────────────────────────────────────────
    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre',
        required=True,
        ondelete='cascade',
        index=True,
    )
    equipment_id = fields.Many2one(
        'cimprod.production.equipment',
        string='Équipement',
        required=True,
        ondelete='restrict',
        index=True,
    )
    event_type = fields.Selection(
        [
            ('stop', 'Arrêt'),
            ('start', 'Démarrage'),
            ('in_service', 'En Service (prise en charge)'),
            ('dumping', 'Délestage'),
            ('purge', 'Vidange'),
            ('cement_change', 'Rénassage (changement type ciment)'),
        ],
        string='Type',
        required=True,
        tracking=True,
    )
    date_start = fields.Datetime(string='Début', required=True, tracking=True)
    date_end = fields.Datetime(string='Fin', tracking=True)
    duration_minutes = fields.Float(
        string='Durée (min)',
        compute='_compute_duration',
        store=True,
        digits=(10, 2),
    )

    # ── Stop-specific ────────────────────────────────────────────
    stop_reason_id = fields.Many2one(
        'cimprod.stop.reason', string='Motif', ondelete='restrict',
    )
    incident_subtype = fields.Selection(
        [
            ('mechanical', 'Mécanique'),
            ('electrical', 'Électrique'),
            ('automation', 'Automatisme'),
            ('process', 'Process'),
            ('other', 'Autre'),
        ],
        string='Sous-type Incident',
    )
    external_description = fields.Text(string='Description Externe')

    # ── Start / in_service ───────────────────────────────────────
    storage_location_id = fields.Many2one(
        'stock.location', string='Lieu de Stockage',
    )
    product_id = fields.Many2one('product.product', string='Produit', tracking=True)
    silo_id = fields.Many2one('cimprod.silo', string='Silo')

    # ── Cement change ────────────────────────────────────────────
    previous_product_id = fields.Many2one('product.product', string='Produit Précédent')
    new_product_id = fields.Many2one('product.product', string='Nouveau Produit')
    final_quantity_before_change_t = fields.Float(string='Qté Finale Avant Changement (t)')

    # ── Purge ────────────────────────────────────────────────────
    purge_cause = fields.Text(string='Cause de Vidange')

    # ── Dumping ──────────────────────────────────────────────────
    dumping_type = fields.Selection(
        [('voluntary', 'Volontaire'), ('forced', 'Forcé'), ('grid', 'Réseau')],
        string='Type de Délestage',
    )

    # ── Traceability ─────────────────────────────────────────────
    description = fields.Text(string='Description Libre')
    source = fields.Selection(
        [('manual', 'Manuel'), ('iot', 'IoT'), ('import', 'Import')],
        string='Source',
        default='manual',
        required=True,
    )
    iot_payload = fields.Text(string='Payload IoT Brut')
    auto_closed = fields.Boolean(
        string='Clôturé Automatiquement',
        help='Vrai si cet arrêt a été fermé par un événement Démarrage ultérieur.',
    )

    # ── Duration ─────────────────────────────────────────────────
    @api.depends('date_start', 'date_end')
    def _compute_duration(self):
        for evt in self:
            if evt.date_start and evt.date_end:
                try:
                    delta = evt.date_end - evt.date_start
                except TypeError:
                    start = fields.Datetime.from_string(evt.date_start)
                    end = fields.Datetime.from_string(evt.date_end)
                    delta = end - start
                evt.duration_minutes = delta.total_seconds() / 60.0
            else:
                evt.duration_minutes = 0.0

    # ── ORM hooks: maintain equipment running state ──────────────
    @api.model
    def create(self, vals):
        record = super(CimprodShiftEvent, self).create(vals)
        record._sync_equipment_state()
        record._auto_close_open_stops()
        return record

    @api.multi
    def write(self, vals):
        result = super(CimprodShiftEvent, self).write(vals)
        if set(vals) & {'event_type', 'date_start', 'date_end', 'product_id'}:
            self._sync_equipment_state()
        return result

    def _sync_equipment_state(self):
        """§4.2 — keep equipment.is_running and current_product_id consistent."""
        for evt in self:
            equip = evt.equipment_id
            if not equip:
                continue
            # Re-derive state from the truly latest event (creation order may vary)
            last = self.search(
                [('equipment_id', '=', equip.id)],
                order='date_start desc, id desc',
                limit=1,
            )
            if last:
                is_running = last.event_type in ('start', 'in_service')
                update = {'is_running': is_running}
                if is_running and last.product_id:
                    update['current_product_id'] = last.product_id.id
                equip.sudo().write(update)

    def _auto_close_open_stops(self):
        """§4.2 — when a start/in_service is saved, auto-close any preceding open stop."""
        for evt in self:
            if evt.event_type not in ('start', 'in_service'):
                continue
            open_stop = self.search([
                ('equipment_id', '=', evt.equipment_id.id),
                ('event_type', '=', 'stop'),
                ('date_end', '=', False),
                ('id', '!=', evt.id),
            ], order='date_start desc', limit=1)
            if open_stop and open_stop.date_start <= evt.date_start:
                open_stop.write({
                    'date_end': evt.date_start,
                    'auto_closed': True,
                })

    # ── VR-002: date_end > date_start for stops ──────────────────
    @api.constrains('event_type', 'date_start', 'date_end')
    def _check_vr002_time_interval(self):
        for evt in self:
            if evt.event_type == 'stop' and evt.date_start and evt.date_end:
                if evt.date_end <= evt.date_start:
                    raise ValidationError(
                        _("VR-002: La date de fin (%s) doit être postérieure "
                          "à la date de début (%s) pour l'arrêt sur %s.")
                        % (evt.date_end, evt.date_start, evt.equipment_id.name)
                    )

    # ── VR-003: no time overlap on same equipment ────────────────
    @api.constrains('register_id', 'equipment_id', 'date_start', 'date_end')
    def _check_vr003_no_overlap(self):
        for evt in self:
            if not evt.date_start:
                continue
            # Within the same register
            conflicts = self.search([
                ('id', '!=', evt.id),
                ('equipment_id', '=', evt.equipment_id.id),
                ('register_id', '=', evt.register_id.id),
            ])
            for other in conflicts:
                if self._intervals_overlap(evt.date_start, evt.date_end,
                                           other.date_start, other.date_end):
                    raise ValidationError(
                        _("VR-003: Chevauchement temporel sur '%s': "
                          "l'événement [%s – %s] chevauche [%s – %s].")
                        % (evt.equipment_id.name,
                           evt.date_start, evt.date_end or '…',
                           other.date_start, other.date_end or '…')
                    )
            # Cross-register: check against previous register on same line
            prev_reg = evt.register_id.prev_register_id
            if prev_reg:
                prev_conflicts = self.search([
                    ('equipment_id', '=', evt.equipment_id.id),
                    ('register_id', '=', prev_reg.id),
                ])
                for other in prev_conflicts:
                    if self._intervals_overlap(evt.date_start, evt.date_end,
                                               other.date_start, other.date_end):
                        raise ValidationError(
                            _("VR-003: Chevauchement avec un événement du registre précédent "
                              "sur '%s'.")
                            % evt.equipment_id.name
                        )

    @staticmethod
    def _intervals_overlap(a_start, a_end, b_start, b_end):
        """Return True if [a_start, a_end) overlaps with [b_start, b_end)."""
        if not a_start or not b_start:
            return False
        # In Odoo 11, falsy fields return False, not None.
        # None end = still-running (treated as open-ended)
        a_open = not a_end
        b_open = not b_end
        
        if a_open and b_open:
            return False  # both open — different events, accept
        
        if a_open:
            return a_start < b_end
        if b_open:
            return b_start < a_end
            
        return a_start < b_end and b_start < a_end

    # ── VR-005: stop reason required subtypes ────────────────────
    @api.constrains('stop_reason_id', 'incident_subtype', 'external_description')
    def _check_vr005_stop_reason_fields(self):
        for evt in self:
            reason = evt.stop_reason_id
            if not reason:
                continue
            if reason.requires_subtype and not evt.incident_subtype:
                raise ValidationError(
                    _("VR-005: Le motif '%s' exige un sous-type d'incident.")
                    % reason.code
                )
            if reason.requires_external_desc and not evt.external_description:
                raise ValidationError(
                    _("VR-005: Le motif '%s' exige une description externe.")
                    % reason.code
                )

    @api.onchange('stop_reason_id')
    def _onchange_stop_reason_id(self):
        """UX hint — clear irrelevant fields and warn the user early (VR-005)."""
        if self.stop_reason_id:
            if not self.stop_reason_id.requires_subtype:
                self.incident_subtype = False
            if not self.stop_reason_id.requires_external_desc:
                self.external_description = False

    # ── VR-006: start / in_service require location and product ──
    @api.constrains('event_type', 'storage_location_id', 'product_id')
    def _check_vr006_start_fields(self):
        for evt in self:
            if evt.event_type in ('start', 'in_service'):
                if not evt.storage_location_id:
                    raise ValidationError(
                        _("VR-006: Le lieu de stockage est requis pour un événement '%s'.")
                        % dict(self._fields['event_type'].selection)[evt.event_type]
                    )
                if not evt.product_id:
                    raise ValidationError(
                        _("VR-006: Le produit est requis pour un événement '%s'.")
                        % dict(self._fields['event_type'].selection)[evt.event_type]
                    )

    # ── VR-007: purge_cause required for purge ───────────────────
    @api.constrains('event_type', 'purge_cause')
    def _check_vr007_purge_cause(self):
        for evt in self:
            if evt.event_type == 'purge' and not evt.purge_cause:
                raise ValidationError(
                    _("VR-007: La cause de vidange est obligatoire pour un événement Vidange.")
                )

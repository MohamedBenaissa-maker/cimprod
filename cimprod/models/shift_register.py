import logging
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)


class CimprodShiftRegister(models.Model):
    _name = 'cimprod.shift.register'
    _description = 'Registre de Poste (document central ALCOA+)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, shift_id'
    _rec_name = 'name'

    # ── Identity ────────────────────────────────────────────────
    name = fields.Char(
        string='Référence',
        compute='_compute_name',
        store=True,
        readonly=True,
    )
    line_id = fields.Many2one(
        'cimprod.production.line',
        string='Ligne',
        required=True,
        ondelete='restrict',
        tracking=True,
    )
    shift_id = fields.Many2one(
        'cimprod.shift',
        string='Poste',
        required=True,
        ondelete='restrict',
        tracking=True,
    )
    date = fields.Date(string='Date', required=True, tracking=True)
    group_id = fields.Many2one(
        'cimprod.shift.group',
        string='Groupe',
        required=True,
        tracking=True,
    )
    chef_poste_id = fields.Many2one(
        'hr.employee',
        string='Chef de Poste',
        required=True,
        tracking=True,
    )
    operator_ids = fields.Many2many(
        'hr.employee',
        'cimprod_register_operator_rel',
        'register_id',
        'employee_id',
        string='Opérateurs',
    )
    prev_register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre Précédent',
        readonly=True,
    )

    # ── Computed times ───────────────────────────────────────────
    time_start = fields.Datetime(
        string='Début', compute='_compute_times', store=True,
    )
    time_end = fields.Datetime(
        string='Fin', compute='_compute_times', store=True,
    )

    # ── State ────────────────────────────────────────────────────
    state = fields.Selection(
        [
            ('draft', 'Brouillon'),
            ('in_progress', 'En cours'),
            ('pending', 'À valider'),
            ('validated', 'Validé'),
            ('approved', 'Approuvé'),
            ('locked', 'Clôturé'),
        ],
        string='État',
        default='draft',
        required=True,
        tracking=True,
        copy=False,
    )

    # ── Child lines ──────────────────────────────────────────────
    event_ids = fields.One2many('cimprod.shift.event', 'register_id', string='Événements')
    production_line_ids = fields.One2many(
        'cimprod.shift.production', 'register_id', string='Production',
    )
    stock_line_ids = fields.One2many(
        'cimprod.shift.stock', 'register_id', string='Stocks Fin de Poste',
    )
    consigne_ids = fields.One2many('cimprod.consigne', 'register_id', string='Consignes')
    remarks = fields.Text(string='Remarques')

    # ── Aggregated KPIs (computed) ───────────────────────────────
    total_production_t = fields.Float(
        string='Production Totale (t)',
        compute='_compute_totals',
        store=True,
        digits=(10, 3),
    )
    total_downtime_h = fields.Float(
        string='Temps Arrêt (h)',
        compute='_compute_totals',
        store=True,
        digits=(10, 2),
    )
    availability = fields.Float(
        string='Disponibilité',
        compute='_compute_kpis',
        store=False,
        digits=(5, 4),
    )
    performance = fields.Float(
        string='Performance',
        compute='_compute_kpis',
        store=False,
        digits=(5, 4),
    )
    quality = fields.Float(
        string='Qualité',
        compute='_compute_kpis',
        store=False,
        digits=(5, 4),
    )
    oee = fields.Float(
        string='OEE',
        compute='_compute_kpis',
        store=False,
        digits=(5, 4),
    )

    # ── PDF attachments ─────────────────────────────────────────
    pdf_attachment_id = fields.Many2one('ir.attachment', string='Rapport de Poste (PDF)')
    daily_pdf_id = fields.Many2one('ir.attachment', string='Rapport Journalier (PDF)')

    _sql_constraints = [
        ('line_shift_date_unique', 'UNIQUE(line_id, shift_id, date)',
         'Un seul registre par ligne × poste × date.'),
    ]

    # ── Computed name: REG/YYYYMMDD/LINE_CODE/SHIFT_CODE ────────
    @api.depends('date', 'line_id.code', 'shift_id.code')
    def _compute_name(self):
        for reg in self:
            if reg.date and reg.line_id and reg.shift_id:
                # Odoo 11 returns dates as strings "YYYY-MM-DD"
                date_str = reg.date.replace('-', '')
                reg.name = 'REG/%s/%s/%s' % (date_str, reg.line_id.code, reg.shift_id.code)
            else:
                reg.name = '/'

    # ── Computed start / end datetimes ───────────────────────────
    @api.depends('date', 'shift_id.time_start', 'shift_id.time_end', 'shift_id.code')
    def _compute_times(self):
        from datetime import datetime, timedelta
        for reg in self:
            if not reg.date or not reg.shift_id:
                reg.time_start = False
                reg.time_end = False
                continue
            from odoo.fields import Date
            d = Date.from_string(reg.date)
            start_h = reg.shift_id.time_start or 0.0
            end_h = reg.shift_id.time_end or 0.0
            s_hh, s_mm = int(start_h), int((start_h % 1) * 60)
            e_hh, e_mm = int(end_h), int((end_h % 1) * 60)
            start_dt = datetime(d.year, d.month, d.day, s_hh, s_mm)
            end_dt = datetime(d.year, d.month, d.day, e_hh, e_mm)
            if end_dt <= start_dt:
                end_dt += timedelta(days=1)
            reg.time_start = start_dt
            reg.time_end = end_dt

    # ── Computed aggregates ──────────────────────────────────────
    @api.depends(
        'production_line_ids.quantity_produced_t',
        'event_ids.duration_minutes',
        'event_ids.event_type',
    )
    def _compute_totals(self):
        for reg in self:
            reg.total_production_t = sum(
                reg.production_line_ids.mapped('quantity_produced_t')
            )
            reg.total_downtime_h = sum(
                (e.duration_minutes or 0.0) / 60.0
                for e in reg.event_ids
                if e.event_type == 'stop'
            )

    @api.multi
    def _compute_kpis(self):
        from odoo.addons.cimprod.services import kpi_engine as ke  # type: ignore[import]
        for reg in self:
            avail, perf, qual, oee = ke.compute_oee(reg)
            reg.availability = avail
            reg.performance = perf
            reg.quality = qual
            reg.oee = oee

    # ── ORM create: auto-link previous register ──────────────────
    @api.model
    def create(self, vals):
        record = super(CimprodShiftRegister, self).create(vals)
        record._link_previous_register()
        return record

    def _link_previous_register(self):
        for reg in self:
            prev = self.search(
                [('line_id', '=', reg.line_id.id), ('id', '!=', reg.id)],
                order='date desc, id desc',
                limit=1,
            )
            if prev:
                reg.prev_register_id = prev.id

    def _send_email_notification(self, template_ref):
        """Send email notification using a mail template."""
        for reg in self:
            try:
                template = self.env.ref(f'cimprod.{template_ref}')
                if template:
                    template.send_mail(reg.id, force_send=True, raise_exception=False)
            except Exception as e:
                _logger.warning(f"Failed to send email notification {template_ref} for {reg.name}: {e}")

    # ── State-machine actions ────────────────────────────────────
    @api.multi
    def action_start(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_("Le registre doit être en état Brouillon pour démarrer."))
        self.write({'state': 'in_progress'})
        self.message_post(
            body=_("Registre démarré par %s.") % self.env.user.name,
            message_type='notification',
        )

    @api.multi
    def action_submit(self):
        """in_progress → pending. Chef de Poste only. Runs VR-001 and VR-008."""
        self.ensure_one()
        if not self.env.user.has_group('cimprod.group_shift_leader'):
            raise UserError(_("Seul le Chef de Poste peut soumettre le registre."))
        if self.state != 'in_progress':
            raise UserError(_("Le registre doit être En cours pour être soumis."))
        self._check_vr001_no_empty_quantities()
        self._check_vr008_shift_continuity()
        self._check_vr009_rotation_integrity()
        self.write({'state': 'pending'})
        self.message_post(
            body=_("Registre soumis à validation par %s.") % self.env.user.name,
        )
        self._send_email_notification('mail_template_register_submitted')

    @api.multi
    def action_validate(self):
        """pending → validated. Chef de Poste signs off."""
        self.ensure_one()
        if not self.env.user.has_group('cimprod.group_shift_leader'):
            raise UserError(_("Seul le Chef de Poste peut valider le registre."))
        if self.state != 'pending':
            raise UserError(_("Le registre doit être À valider."))
        self.write({'state': 'validated'})
        self.message_post(body=_("Registre validé par %s.") % self.env.user.name)

    @api.multi
    def action_approve(self):
        """validated → approved. Chef de Service signs off."""
        self.ensure_one()
        if not self.env.user.has_group('cimprod.group_service_manager'):
            raise UserError(_("Seul le Chef de Service peut approuver le registre."))
        if self.state != 'validated':
            raise UserError(_("Le registre doit être Validé."))
        self.write({'state': 'approved'})
        self.message_post(body=_("Registre approuvé par %s.") % self.env.user.name)
        self._send_email_notification('mail_template_register_approved')
        self._try_generate_daily_report()

    @api.multi
    def action_lock(self):
        """approved → locked. System call after daily PDF. Makes record immutable."""
        for reg in self:
            if reg.state != 'approved':
                continue
            reg.write({'state': 'locked'})
            reg.message_post(body=_("Registre clôturé (verrouillé)."))

    @api.multi
    def action_reject(self, reason=''):
        """validated/pending → in_progress. Chef de Service with mandatory reason."""
        self.ensure_one()
        if not self.env.user.has_group('cimprod.group_service_manager'):
            raise UserError(_("Seul le Chef de Service peut rejeter le registre."))
        if self.state not in ('validated', 'pending'):
            raise UserError(_("Seul un registre Validé ou À valider peut être rejeté."))
        self.write({'state': 'in_progress'})
        body = _("Registre rejeté par %(user)s.%(reason)s") % {
            'user': self.env.user.name,
            'reason': ('\nMotif: ' + reason) if reason else '',
        }
        self.message_post(body=body, message_type='comment')
        self._send_email_notification('mail_template_register_rejected')

    # ── Immutability guard on locked records ─────────────────────
    @api.multi
    def write(self, vals):
        for reg in self:
            if reg.state == 'locked' and set(vals.keys()) - {'state', 'daily_pdf_id'}:
                raise ValidationError(
                    _("Le registre %s est clôturé et ne peut plus être modifié.") % reg.name
                )
        return super(CimprodShiftRegister, self).write(vals)

    # ── VR-001: no zero-quantity production lines at submit ──────
    def _check_vr001_no_empty_quantities(self):
        for line in self.production_line_ids:
            if not line.quantity_produced_t or line.quantity_produced_t <= 0:
                raise ValidationError(
                    _("VR-001: La quantité produite sur %s doit être > 0 avant soumission.")
                    % line.equipment_id.name
                )

    # ── VR-008: equipment continuity at shift handover ───────────
    def _check_vr008_shift_continuity(self):
        if not self.prev_register_id:
            return
        running_equipment = self.prev_register_id.event_ids.filtered(
            lambda e: e.event_type in ('start', 'in_service')
        ).mapped('equipment_id') - self.prev_register_id.event_ids.filtered(
            lambda e: e.event_type == 'stop'
        ).mapped('equipment_id')
        for equip in running_equipment:
            has_handover = self.event_ids.filtered(
                lambda e: e.equipment_id == equip and e.event_type == 'in_service'
            )
            if not has_handover:
                self.message_post(
                    body=_(
                        "VR-008 AVERTISSEMENT: L'équipement %s était en marche en fin de "
                        "poste précédent mais aucun événement 'En Service' n'a été saisi "
                        "pour ce poste. Signalé dans le rapport PDF."
                    ) % equip.tech_code,
                    message_type='notification',
                )

    # ── VR-009: group must match rotation engine ─────────────────
    def _check_vr009_rotation_integrity(self):
        """VR-009: group_id must match the Rotation Engine for (date, shift, line).

        A mismatch means someone manually overrode the auto-fill; it requires
        explicit Chef de Service approval (register stays in 'in_progress').
        """
        from odoo.addons.cimprod.services import rotation_engine as re  # type: ignore[import]
        for reg in self:
            if not (reg.date and reg.shift_id and reg.line_id and reg.group_id):
                continue
            expected_group, _chef, _ops = re.get_group_for(
                reg.date, reg.shift_id.code, reg.line_id.code, self.env,
            )
            if expected_group and expected_group != reg.group_id:
                raise ValidationError(
                    _("VR-009: Le groupe '%s' ne correspond pas à la rotation calculée "
                      "('%s' attendu pour ce poste/ligne/date). "
                      "Corrigez le groupe ou demandez une approbation manuelle au "
                      "Chef de Service.")
                    % (reg.group_id.name, expected_group.name)
                )

    # ── VR-010: daily PDF only when all 3 shifts approved ────────
    def _try_generate_daily_report(self):
        """Called after each approval — generates the consolidated daily PDF if all 3 shifts done."""
        siblings = self.search([
            ('line_id', '=', self.line_id.id),
            ('date', '=', self.date),
        ])
        if all(s.state in ('approved', 'locked') for s in siblings) and len(siblings) >= 3:
            siblings.action_generate_daily_report()

    @api.multi
    def action_open_shift_close_wizard(self):
        self.ensure_one()
        return {
            'name': _("Clôturer le Poste"),
            'type': 'ir.actions.act_window',
            'res_model': 'cimprod.shift.close.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_register_id': self.id},
        }

    @api.multi
    def action_open_cement_change_wizard(self):
        self.ensure_one()
        return {
            'name': _("Changement Type Ciment (R→N)"),
            'type': 'ir.actions.act_window',
            'res_model': 'cimprod.cement.change.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_register_id': self.id},
        }

    @api.multi
    def action_generate_shift_report(self):
        """Generate individual shift register PDF attachment."""
        for reg in self:
            if not reg.pdf_attachment_id:
                report = self.env['ir.actions.report'].search(
                    [('model', '=', 'cimprod.shift.register'),
                     ('report_name', '=', 'cimprod.daily_report_template')],
                    limit=1
                )
                if report:
                    pdf_content, _ = report.render_qweb_pdf([reg.id])
                    filename = 'Registre_de_Poste_%s.pdf' % reg.name.replace('/', '_')
                    attachment = self.env['ir.attachment'].create({
                        'name': filename,
                        'datas': pdf_content,
                        'datas_fname': filename,
                        'res_model': 'cimprod.shift.register',
                        'res_id': reg.id,
                    })
                    reg.write({'pdf_attachment_id': attachment.id})

    @api.multi
    def action_generate_daily_report(self):
        """VR-010: generate consolidated daily PDF for all 3 shifts of the day."""
        if not self:
            return

        reg = self[0]
        siblings = self.search([
            ('line_id', '=', reg.line_id.id),
            ('date', '=', reg.date),
        ])

        if not all(s.state in ('approved', 'locked') for s in siblings):
            return

        if not siblings.mapped('pdf_attachment_id'):
            return

        report = self.env['ir.actions.report'].search(
            [('model', '=', 'cimprod.shift.register'),
             ('report_name', '=', 'cimprod.daily_report_template')],
            limit=1
        )

        if not report:
            return

        pdf_content, _ = report.render_qweb_pdf(siblings.ids)
        filename = 'Registre_Journalier_%s_%s.pdf' % (
            reg.line_id.code,
            reg.date.strftime('%Y%m%d')
        )

        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'datas': pdf_content,
            'datas_fname': filename,
            'res_model': 'cimprod.shift.register',
            'res_id': siblings[0].id,
        })

        for sibling in siblings:
            sibling.write({'daily_pdf_id': attachment.id})

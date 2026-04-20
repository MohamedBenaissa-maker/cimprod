from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ShiftCloseWizard(models.TransientModel):
    """Runs all shift validations, computes KPIs, then locks the register."""

    _name = 'cimprod.shift.close.wizard'
    _description = 'Assistant Clôture de Poste'

    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre à Clôturer',
        required=True,
    )
    summary = fields.Text(
        string='Résumé de Validation',
        readonly=True,
    )
    has_warnings = fields.Boolean(readonly=True)

    @api.onchange('register_id')
    def _onchange_register_id(self):
        """Compute summary and warnings when register is selected."""
        if not self.register_id:
            self.summary = False
            self.has_warnings = False
            return

        reg = self.register_id
        lines = []
        warnings = []

        lines.append(
            _("Registre: %(name)s") % {'name': reg.name}
        )
        lines.append(
            _("Équipe: %(group)s") % {'group': reg.group_id.name}
        )
        lines.append(
            _("Production: %(prod)s t") % {'prod': reg.total_production_t}
        )
        lines.append(
            _("Arrêts: %(downtime)s h") % {'downtime': reg.total_downtime_h}
        )
        lines.append(
            _("OEE: %(oee).2f%%") % {'oee': reg.oee * 100}
        )

        for prod in reg.production_line_ids:
            if not prod.quantity_produced_t or prod.quantity_produced_t <= 0:
                warnings.append(
                    _("⚠ Quantité nulle sur %s") % prod.equipment_id.name
                )

        for stock in reg.stock_line_ids:
            try:
                stock._check_delta_sanity()
            except ValidationError as e:
                warnings.append(_("⚠ Stock: %s") % str(e))

        if reg.event_ids.filtered(lambda e: e.event_type == 'anomaly'):
            warnings.append(_("⚠ Des anomalies ont été détectées"))

        summary_text = '\n'.join(lines)
        if warnings:
            summary_text += '\n\n' + '\n'.join(warnings)

        self.summary = summary_text
        self.has_warnings = len(warnings) > 0

    @api.multi
    def action_validate_and_close(self):
        """Run all VR checks and transition the register to approved → locked."""
        self.ensure_one()
        reg = self.register_id
        errors = []

        # VR-001
        for prod in reg.production_line_ids:
            if not prod.quantity_produced_t or prod.quantity_produced_t <= 0:
                errors.append(
                    _("VR-001: Quantité nulle sur %s.") % prod.equipment_id.name
                )

        # VR-002 / VR-003 — already enforced at event level by @api.constrains

        # Delta sanity on stock lines
        for stock in reg.stock_line_ids:
            stock._check_delta_sanity()

        if errors:
            raise ValidationError('\n'.join(errors))

        # Generate shift-level PDF (step 8)
        reg.action_generate_shift_report()

        reg.action_lock()
        return {'type': 'ir.actions.act_window_close'}

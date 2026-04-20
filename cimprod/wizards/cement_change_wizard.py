from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CementChangeWizard(models.TransientModel):
    """VR-004 — enforce R→N only; forbid N→R cement-type change."""

    _name = 'cimprod.cement.change.wizard'
    _description = 'Assistant Changement Type Ciment (R→N uniquement)'

    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre',
        required=True,
    )
    equipment_id = fields.Many2one(
        'cimprod.production.equipment',
        string='Équipement',
        required=True,
    )
    previous_product_id = fields.Many2one(
        'product.product',
        string='Produit Actuel',
        required=True,
    )
    new_product_id = fields.Many2one(
        'product.product',
        string='Nouveau Produit',
        required=True,
    )
    final_quantity_before_change_t = fields.Float(
        string='Quantité Finale Avant Changement (t)',
        required=True,
        digits=(10, 3),
    )

    @api.onchange('register_id')
    def _onchange_register_id(self):
        """Filter equipment to those in the register's line."""
        if self.register_id:
            line_equips = self.register_id.line_id.equipment_ids
            return {'domain': {'equipment_id': [('id', 'in', line_equips.ids)]}}

    @api.onchange('equipment_id', 'register_id')
    def _onchange_equipment_id(self):
        """Suggest current product from active production line."""
        if self.equipment_id and self.register_id:
            active_prod = self.register_id.production_line_ids.filtered(
                lambda p: p.equipment_id == self.equipment_id
            )
            if active_prod:
                self.previous_product_id = active_prod[0].product_id.id

    @api.constrains('previous_product_id', 'new_product_id')
    def _check_vr004_direction(self):
        for wiz in self:
            if not wiz.previous_product_id or not wiz.new_product_id:
                continue
            prev_tier = wiz.previous_product_id.product_tmpl_id.quality_tier
            new_tier = wiz.new_product_id.product_tmpl_id.quality_tier
            if prev_tier == 'N' and new_tier == 'R':
                raise ValidationError(
                    _("VR-004: Le changement N→R est interdit "
                      "(on ne peut pas descendre vers un ciment de qualité inférieure). "
                      "Seul le changement R→N est autorisé.")
                )

    @api.constrains('final_quantity_before_change_t')
    def _check_vr004_quantity(self):
        for wiz in self:
            if not wiz.final_quantity_before_change_t or \
                    wiz.final_quantity_before_change_t <= 0:
                raise ValidationError(
                    _("VR-004: La quantité finale avant changement de type doit être > 0.")
                )

    @api.multi
    def action_confirm(self):
        """Create the cement_change event and update the production line."""
        self.ensure_one()
        self._check_vr004_direction()
        self._check_vr004_quantity()

        event_vals = {
            'register_id': self.register_id.id,
            'equipment_id': self.equipment_id.id,
            'event_type': 'cement_change',
            'date_start': fields.Datetime.now(),
            'previous_product_id': self.previous_product_id.id,
            'new_product_id': self.new_product_id.id,
            'final_quantity_before_change_t': self.final_quantity_before_change_t,
        }
        self.env['cimprod.shift.event'].create(event_vals)

        # §4.2 — auto-close old production line, open new one
        old_prod = self.register_id.production_line_ids.filtered(
            lambda p: p.equipment_id == self.equipment_id
                      and p.product_id == self.previous_product_id
        )
        if old_prod:
            old_prod[:1].write({'realization_t': self.final_quantity_before_change_t})

        self.env['cimprod.shift.production'].create({
            'register_id': self.register_id.id,
            'equipment_id': self.equipment_id.id,
            'product_id': self.new_product_id.id,
            'running_hours': 0.0,
            'stop_hours': 0.0,
            'quantity_produced_t': 0.0,
        })
        return {'type': 'ir.actions.act_window_close'}

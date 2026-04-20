from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CimprodShiftProduction(models.Model):
    _name = 'cimprod.shift.production'
    _description = 'Ligne de Production par Poste'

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
    )
    product_id = fields.Many2one(
        'product.product',
        string='Produit',
        required=True,
    )
    silo_id = fields.Many2one('cimprod.silo', string='Silo')
    running_hours = fields.Float(string='Heures de Marche', required=True, digits=(10, 2))
    stop_hours = fields.Float(string='Heures d\'Arrêt', required=True, digits=(10, 2))
    quantity_produced_t = fields.Float(
        string='Quantité Produite (t)',
        required=True,
        digits=(10, 3),
    )
    realization_t = fields.Float(
        string='Réalisation (t livrée en aval)',
        digits=(10, 3),
    )
    daily_quantity_t = fields.Float(
        string='Cumul Journalier (t)',
        compute='_compute_daily_quantity',
        store=False,
        digits=(10, 3),
    )

    @api.multi
    def _compute_daily_quantity(self):
        for line in self:
            siblings = self.search([
                ('register_id.line_id', '=', line.register_id.line_id.id),
                ('register_id.date', '=', line.register_id.date),
                ('equipment_id', '=', line.equipment_id.id),
                ('product_id', '=', line.product_id.id),
            ])
            line.daily_quantity_t = sum(siblings.mapped('quantity_produced_t'))

    @api.constrains('quantity_produced_t')
    def _check_quantity_positive(self):
        """VR-001 soft guard on the line itself (hard check at register submit)."""
        for line in self:
            if line.quantity_produced_t < 0:
                raise ValidationError(
                    _("VR-001: La quantité produite ne peut pas être négative.")
                )

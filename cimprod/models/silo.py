from odoo import models, fields, api


class CimprodSilo(models.Model):
    _name = 'cimprod.silo'
    _description = 'Silo de Stockage Ciment'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Nom du Silo', required=True)
    code = fields.Char(string='Code', required=True, size=20)
    equipment_id = fields.Many2one(
        'cimprod.production.equipment',
        string='Équipement Alimentant',
        required=True,
        ondelete='restrict',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Produit',
        required=True,
    )
    capacity_t = fields.Float(string='Capacité (t)', required=True)
    current_stock_t = fields.Float(
        string='Stock Actuel (t)',
        compute='_compute_current_stock',
        store=False,
    )

    _sql_constraints = [
        ('code_unique', 'UNIQUE(code)', 'Le code silo doit être unique.'),
    ]

    @api.multi
    def _compute_current_stock(self):
        StockLine = self.env['cimprod.shift.stock']
        for silo in self:
            last = StockLine.search(
                [('silo_id', '=', silo.id)],
                order='register_id desc',
                limit=1,
            )
            silo.current_stock_t = last.stock_end_shift_t if last else 0.0

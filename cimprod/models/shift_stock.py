from odoo import models, fields, api, _


class CimprodShiftStock(models.Model):
    _name = 'cimprod.shift.stock'
    _description = 'Stock Silo Fin de Poste'

    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre',
        required=True,
        ondelete='cascade',
        index=True,
    )
    silo_id = fields.Many2one(
        'cimprod.silo',
        string='Silo',
        required=True,
        ondelete='restrict',
    )
    stock_end_shift_t = fields.Float(
        string='Stock Fin de Poste (t)',
        required=True,
        digits=(10, 3),
    )
    stock_start_shift_t = fields.Float(
        string='Stock Début de Poste (t)',
        digits=(10, 3),
        help='Initialisé automatiquement à partir du stock fin du poste précédent.',
    )
    delta_t = fields.Float(
        string='Δ Stock (t)',
        compute='_compute_delta',
        store=True,
        digits=(10, 3),
    )

    @api.depends('stock_end_shift_t', 'stock_start_shift_t')
    def _compute_delta(self):
        for line in self:
            line.delta_t = line.stock_end_shift_t - line.stock_start_shift_t

    @api.model
    def create(self, vals):
        record = super(CimprodShiftStock, self).create(vals)
        record._fill_start_stock()
        return record

    def _fill_start_stock(self):
        """Pull stock_start_shift_t from the previous register's end value."""
        for line in self:
            if line.stock_start_shift_t:
                continue
            prev = self.search(
                [
                    ('silo_id', '=', line.silo_id.id),
                    ('id', '!=', line.id),
                ],
                order='register_id desc, id desc',
                limit=1,
            )
            if prev:
                line.stock_start_shift_t = prev.stock_end_shift_t

    @api.multi
    def _check_delta_sanity(self):
        """§4.2 — flag if |delta_t - (produced - realized)| > 5% of expected.
        Not a hard constraint; logged on the register's chatter.
        """
        for line in self:
            prod_lines = line.register_id.production_line_ids.filtered(
                lambda p: p.silo_id == line.silo_id
            )
            expected = sum(p.quantity_produced_t - p.realization_t for p in prod_lines)
            if expected and abs(line.delta_t - expected) > 0.05 * abs(expected):
                line.register_id.message_post(
                    body=_(
                        "Anomalie stock silo %s: delta_t=%.2f t, attendu=%.2f t "
                        "(écart > 5%%)."
                    ) % (line.silo_id.name, line.delta_t, expected),
                    message_type='notification',
                )

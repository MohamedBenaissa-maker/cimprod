from odoo import models, fields


class CimprodProductionZone(models.Model):
    _name = 'cimprod.production.zone'
    _description = 'Zone de Production'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Nom', required=True)
    code = fields.Selection(
        [('cru', 'Cru'), ('cuisson', 'Cuisson'), ('ciment', 'Ciment')],
        string='Type de Zone',
        required=True,
    )
    line_id = fields.Many2one(
        'cimprod.production.line',
        string='Ligne de Production',
        required=True,
        ondelete='cascade',
    )
    equipment_ids = fields.One2many(
        'cimprod.production.equipment', 'zone_id', string='Équipements',
    )

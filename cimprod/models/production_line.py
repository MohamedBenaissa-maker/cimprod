from odoo import models, fields


class CimprodProductionLine(models.Model):
    _name = 'cimprod.production.line'
    _description = 'Ligne de Production'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Nom', required=True, tracking=True)
    code = fields.Char(string='Code', required=True, size=10, tracking=True)
    zone_ids = fields.One2many('cimprod.production.zone', 'line_id', string='Zones')
    active = fields.Boolean(default=True, tracking=True)

    _sql_constraints = [
        ('code_unique', 'UNIQUE(code)', 'Le code de ligne doit être unique.'),
    ]

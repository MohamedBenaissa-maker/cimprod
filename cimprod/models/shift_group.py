from odoo import models, fields


class CimprodShiftGroup(models.Model):
    _name = 'cimprod.shift.group'
    _description = 'Groupe de Rotation (A / B / C / D)'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Nom du Groupe', required=True)
    code = fields.Selection(
        [('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')],
        string='Code',
        required=True,
    )
    member_ids = fields.One2many(
        'cimprod.shift.group.member', 'group_id', string='Membres',
    )
    chef_poste_id = fields.Many2one(
        'hr.employee',
        string='Chef de Poste',
        required=True,
        domain="[('job_id.name', 'ilike', 'Chef')]",
    )
    line_id = fields.Many2one(
        'cimprod.production.line',
        string='Ligne Principale',
        help='Ligne de production à laquelle ce groupe est principalement affecté.',
    )

    _sql_constraints = [
        ('code_line_unique', 'UNIQUE(code, line_id)',
         'Un seul groupe par code (A/B/C/D) par ligne.'),
    ]

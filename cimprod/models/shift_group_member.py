from odoo import models, fields


class CimprodShiftGroupMember(models.Model):
    _name = 'cimprod.shift.group.member'
    _description = "Membre d'un Groupe de Poste"

    group_id = fields.Many2one(
        'cimprod.shift.group',
        string='Groupe',
        required=True,
        ondelete='cascade',
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employé',
        required=True,
    )
    role = fields.Selection(
        [('leader', 'Chef de Poste'), ('operator', 'Opérateur')],
        string='Rôle',
        required=True,
        default='operator',
    )
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('employee_group_unique', 'UNIQUE(employee_id, group_id)',
         'Un employé ne peut appartenir qu\'à un groupe à la fois.'),
    ]

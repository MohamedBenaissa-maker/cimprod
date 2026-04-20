from odoo import models, fields, api


class ResUsers(models.Model):
    _inherit = 'res.users'

    shift_group_member_id = fields.Many2one(
        'cimprod.shift.group.member',
        string='Membre Groupe Poste',
        ondelete='set null',
    )
    managed_line_id = fields.Many2one(
        'cimprod.production.line',
        string='Ligne Gérée',
        help='Ligne affectée au Chef de Service (utilisée par les règles de visibilité).',
    )
    current_shift_group_id = fields.Many2one(
        'cimprod.shift.group',
        compute='_compute_current_shift_group',
        string='Groupe Poste Actuel',
        store=False,
    )

    @api.depends('shift_group_member_id')
    def _compute_current_shift_group(self):
        for user in self:
            user.current_shift_group_id = user.shift_group_member_id.group_id

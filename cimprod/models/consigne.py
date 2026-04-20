from odoo import models, fields


class CimprodConsigne(models.Model):
    _name = 'cimprod.consigne'
    _description = 'Consigne de Poste'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, create_date desc'

    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre',
        required=True,
        ondelete='cascade',
        index=True,
    )
    author_id = fields.Many2one(
        'res.users',
        string='Auteur',
        required=True,
        default=lambda self: self.env.user,
    )
    content = fields.Text(string='Contenu', required=True)
    priority = fields.Selection(
        [('info', 'Info'), ('warn', 'Attention'), ('critical', 'Critique')],
        string='Priorité',
        default='info',
        required=True,
    )
    acknowledged_by_ids = fields.Many2many(
        'res.users',
        'cimprod_consigne_ack_rel',
        'consigne_id',
        'user_id',
        string='Accusés de Réception',
    )

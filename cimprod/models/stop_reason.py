from odoo import models, fields


class CimprodStopReason(models.Model):
    _name = 'cimprod.stop.reason'
    _description = "Motif d'Arrêt"
    _order = 'sequence, code'

    code = fields.Char(string='Code', required=True, size=10)
    name = fields.Char(string='Libellé (FR)', required=True)
    name_en = fields.Char(string='Label (EN)')
    category = fields.Selection(
        [
            ('planned', 'Planifié'),
            ('unplanned', 'Non planifié'),
            ('operational', 'Opérationnel'),
            ('external', 'Externe'),
        ],
        string='Catégorie',
        required=True,
    )
    requires_subtype = fields.Boolean(
        string='Sous-type requis',
        help='Vrai pour IM, IE, IA, IPF — impose le champ incident_subtype.',
    )
    requires_external_desc = fields.Boolean(
        string='Description externe requise',
        help='Vrai pour EU, EA — impose le champ external_description.',
    )
    color = fields.Integer(string='Couleur', default=0)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('code_unique', 'UNIQUE(code)', 'Le code de motif doit être unique.'),
    ]

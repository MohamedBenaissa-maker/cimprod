from odoo import models, fields


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    quality_tier = fields.Selection(
        [('R', 'Régulier'), ('N', 'Noble')],
        string='Niveau Qualité Ciment',
        help=(
            'Classification ciment: R=Régulier (standard), N=Noble (haute résistance). '
            'Le changement N→R est interdit (règle VR-004).'
        ),
    )

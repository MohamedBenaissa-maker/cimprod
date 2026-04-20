from odoo import models, fields


class CimprodShift(models.Model):
    _name = 'cimprod.shift'
    _description = 'Définition de Poste (Nuit / Matin / Après-midi)'
    _order = 'time_start'

    name = fields.Char(string='Nom', required=True)
    code = fields.Selection(
        [('N', 'Nuit'), ('M', 'Matin'), ('A', 'Après-midi')],
        string='Code',
        required=True,
    )
    time_start = fields.Float(string='Heure Début', help='Ex: 22.0 = 22h00')
    time_end = fields.Float(string='Heure Fin', help='Ex: 6.0 = 06h00')
    duration_h = fields.Float(string='Durée (h)', default=8.0)

    _sql_constraints = [
        ('code_unique', 'UNIQUE(code)', 'Le code de poste doit être unique.'),
    ]

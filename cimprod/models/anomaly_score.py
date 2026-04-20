from odoo import models, fields


class CimprodAnomalyScore(models.Model):
    _name = 'cimprod.anomaly.score'
    _description = 'Score de Maintenance Prédictive (IsolationForest)'
    _order = 'date desc, equipment_id'

    date = fields.Date(string='Date', required=True)
    equipment_id = fields.Many2one(
        'cimprod.production.equipment',
        string='Équipement',
        required=True,
        ondelete='cascade',
    )
    score = fields.Float(
        string='Score Anomalie (0–1)',
        digits=(5, 4),
        help='0 = normal, 1 = très anormal. Seuils: ≥0.7 élevé, 0.4–0.7 moyen.',
    )
    risk = fields.Selection(
        [('low', 'Faible'), ('medium', 'Moyen'), ('high', 'Élevé')],
        string='Niveau de Risque',
        required=True,
        default='low',
    )
    features_json = fields.Text(
        string='Features (JSON)',
        help='Dictionnaire des features ayant alimenté le score (pour explicabilité).',
    )
    model_version = fields.Char(string='Version Modèle', size=20)

    _sql_constraints = [
        ('date_equip_unique', 'UNIQUE(date, equipment_id)',
         'Un seul score par date et par équipement.'),
    ]

    def action_cron_anomaly_scoring(self):
        """Cron entry point for anomaly scoring.
        Calculates risk score for each equipment and creates a snapshot.
        """
        from odoo.addons.cimprod.services import anomaly_engine as _ae
        from datetime import date
        for equip in self.env['cimprod.production.equipment'].search([]):
            try:
                score, risk, feats = _ae.score_equipment(equip, self.env)
            except NotImplementedError:
                continue
            except Exception as exc:
                self.env['ir.logging'].sudo().create({
                    'name': 'cimprod.anomaly_engine',
                    'type': 'server',
                    'level': 'ERROR',
                    'dbname': self.env.cr.dbname,
                    'message': 'Anomaly scoring failed for %s: %s' % (equip.tech_code, exc),
                    'path': 'cron_anomaly_scoring',
                    'func': 'score_equipment',
                    'line': '0',
                })
                continue

            self.sudo().create({
                'date': date.today(),
                'equipment_id': equip.id,
                'score': score,
                'risk': risk,
                'features_json': feats,
            })

from odoo import models, fields


class CimprodKpiSnapshot(models.Model):
    _name = 'cimprod.kpi.snapshot'
    _description = 'Snapshot KPI Journalier (matérialisé par cron)'
    _order = 'date desc, line_id, equipment_id'

    date = fields.Date(string='Date', required=True)
    line_id = fields.Many2one('cimprod.production.line', string='Ligne', required=True)
    equipment_id = fields.Many2one('cimprod.production.equipment', string='Équipement')

    availability = fields.Float(string='Disponibilité', digits=(5, 4))
    performance = fields.Float(string='Performance', digits=(5, 4))
    quality = fields.Float(string='Qualité', digits=(5, 4))
    oee = fields.Float(string='OEE', digits=(5, 4))
    mtbf_hours = fields.Float(string='MTBF (h)', digits=(10, 2))
    mttr_hours = fields.Float(string='MTTR (h)', digits=(10, 2))
    total_production_t = fields.Float(string='Production Totale (t)', digits=(10, 3))
    total_downtime_h = fields.Float(string='Arrêts Totaux (h)', digits=(10, 2))
    unplanned_downtime_h = fields.Float(string='Arrêts Non Planifiés (h)', digits=(10, 2))

    _sql_constraints = [
        ('date_line_equip_unique', 'UNIQUE(date, line_id, equipment_id)',
         'Un seul snapshot par date/ligne/équipement.'),
    ]

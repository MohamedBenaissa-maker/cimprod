from odoo import models
from datetime import datetime


class CimprodDailyReport(models.AbstractModel):
    _name = 'report.cimprod.daily_report'
    _description = 'Rapport Journalier CIMPROD'

    def _get_report_values(self, docids, data=None):
        return {
            'doc_ids': docids,
            'doc_model': 'cimprod.shift.register',
            'docs': self.env['cimprod.shift.register'].browse(docids),
            'datetime': datetime,
        }

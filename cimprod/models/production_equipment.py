from odoo import models, fields, api


class CimprodProductionEquipment(models.Model):
    _name = 'cimprod.production.equipment'
    _description = 'Équipement de Production (délègue à mrp.workcenter)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _inherits = {'mrp.workcenter': 'workcenter_id'}

    workcenter_id = fields.Many2one(
        'mrp.workcenter',
        string='Poste de Travail',
        required=True,
        ondelete='cascade',
        auto_join=True,
    )
    tech_code = fields.Char(string='Code Technique', required=True, size=20)
    equipment_type = fields.Selection(
        [
            ('crusher', 'Concasseur'),
            ('ball_mill', 'Broyeur Ciment'),
            ('vrm', 'VRM'),
            ('kiln', 'Four'),
            ('other', 'Autre'),
        ],
        string='Type',
        required=True,
    )
    zone_id = fields.Many2one(
        'cimprod.production.zone',
        string='Zone',
        required=True,
        ondelete='restrict',
    )
    nominal_rate_tph = fields.Float(
        string='Cadence Nominale (t/h)',
        help='Débit nominal retenu pour le calcul Performance OEE.',
    )
    silo_ids = fields.One2many('cimprod.silo', 'equipment_id', string='Silos')
    current_product_id = fields.Many2one(
        'product.product',
        string='Produit en Cours',
        tracking=True,
    )
    # Stored so the dashboard can query without re-computing on every load
    is_running = fields.Boolean(
        string='En Marche',
        default=False,
        tracking=True,
    )
    # Computed nightly by the KPI cron and written back (store=True via explicit write)
    mtbf_hours = fields.Float(string='MTBF (h, 30 j)', digits=(10, 2))
    mttr_hours = fields.Float(string='MTTR (h, 30 j)', digits=(10, 2))
    oee = fields.Float(string='OEE Dernier Poste', digits=(5, 4))

    _sql_constraints = [
        ('tech_code_unique', 'UNIQUE(tech_code)', 'Le code technique doit être unique.'),
    ]

    # ── KPI refresh (called by nightly cron, step 6) ────────────
    @api.multi
    def action_refresh_kpis(self):
        """Recompute MTBF, MTTR, OEE and write them back (store=True equivalent)."""
        from odoo.addons.cimprod.services import kpi_engine as ke  # type: ignore[import]
        for equip in self:
            mtbf = ke.compute_mtbf(equip, self.env)
            mttr = ke.compute_mttr(equip, self.env)
            equip.write({'mtbf_hours': mtbf, 'mttr_hours': mttr})

    # ── line convenience (read-through zone) ────────────────────
    @api.multi
    def _get_line(self):
        return self.zone_id.line_id

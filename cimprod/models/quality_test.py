from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CimprodQualityTest(models.Model):
    _name = 'cimprod.quality.test'
    _description = 'Test de Qualité — Conformité Ciment EN 197-1'
    _order = 'date desc, equipment_id'

    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre de Poste',
        required=True,
        ondelete='cascade',
    )
    equipment_id = fields.Many2one(
        'cimprod.production.equipment',
        string='Équipement',
        required=True,
    )
    date = fields.Datetime(string='Date du Test', required=True, default=fields.Datetime.now)
    test_type = fields.Selection(
        [
            ('blaine', 'Blaine'),
            ('residue', 'Résidu 200 µm'),
            ('strength_2d', 'Résistance 2j'),
            ('strength_7d', 'Résistance 7j'),
            ('strength_28d', 'Résistance 28j'),
            ('lsf', 'Facteur Chaux'),
            ('free_lime', 'Chaux Libre'),
        ],
        string='Type de Test',
        required=True,
    )
    measured_value = fields.Float(string='Valeur Mesurée', required=True, digits=(5, 2))
    unit = fields.Char(string='Unité', size=20)
    lower_spec = fields.Float(string='Limite Inf. Spec (LSL)', digits=(5, 2))
    upper_spec = fields.Float(string='Limite Sup. Spec (USL)', digits=(5, 2))
    result = fields.Selection(
        [('conforming', 'Conforme'), ('non_conforming', 'Non-conforme'), ('warning', 'Avertissement')],
        string='Résultat',
        compute='_compute_result',
        store=True,
    )
    conformity_percentage = fields.Float(
        string='Conformité (%)',
        compute='_compute_conformity',
        store=False,
        digits=(5, 2),
    )
    notes = fields.Text(string='Notes')

    @api.depends('measured_value', 'lower_spec', 'upper_spec')
    def _compute_result(self):
        for test in self:
            if not test.measured_value:
                test.result = 'warning'
                continue

            in_spec = True
            if test.lower_spec and test.measured_value < test.lower_spec:
                in_spec = False
            if test.upper_spec and test.measured_value > test.upper_spec:
                in_spec = False

            if in_spec:
                test.result = 'conforming'
            else:
                test.result = 'non_conforming'

    @api.depends('measured_value', 'lower_spec', 'upper_spec')
    def _compute_conformity(self):
        for test in self:
            if not test.lower_spec or not test.upper_spec or not test.measured_value:
                test.conformity_percentage = 0.0
                continue

            spec_range = test.upper_spec - test.lower_spec
            center = (test.upper_spec + test.lower_spec) / 2.0

            if spec_range == 0:
                test.conformity_percentage = 100.0 if test.measured_value == test.lower_spec else 0.0
                continue

            distance_from_center = abs(test.measured_value - center)
            half_range = spec_range / 2.0

            conformity = max(0.0, 100.0 * (1.0 - distance_from_center / half_range))
            test.conformity_percentage = min(100.0, conformity)

    @api.constrains('measured_value', 'lower_spec', 'upper_spec')
    def _check_spec_limits(self):
        for test in self:
            if test.lower_spec and test.upper_spec and test.lower_spec >= test.upper_spec:
                raise ValidationError(
                    _("Limite inférieure doit être < limite supérieure.")
                )


class CimprodQualityConformity(models.Model):
    _name = 'cimprod.quality.conformity'
    _description = 'Évaluation Conformité Quotidienne'
    _order = 'date desc'

    register_id = fields.Many2one(
        'cimprod.shift.register',
        string='Registre de Poste',
        required=True,
        ondelete='cascade',
        unique=True,
    )
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today)
    conforming_tests = fields.Integer(string='Tests Conformes', compute='_compute_stats', store=False)
    total_tests = fields.Integer(string='Total Tests', compute='_compute_stats', store=False)
    conformity_rate = fields.Float(
        string='Taux de Conformité (%)',
        compute='_compute_stats',
        store=False,
        digits=(5, 2),
    )
    quality_grade = fields.Selection(
        [
            ('excellent', 'Excellent (95-100%)'),
            ('good', 'Bon (85-95%)'),
            ('acceptable', 'Acceptable (70-85%)'),
            ('poor', 'Faible (<70%)'),
        ],
        string='Grade de Qualité',
        compute='_compute_grade',
        store=False,
    )
    critical_failures = fields.Integer(string='Défauts Critiques', compute='_compute_failures', store=False)
    major_failures = fields.Integer(string='Défauts Majeurs', compute='_compute_failures', store=False)

    @api.depends('register_id')
    def _compute_stats(self):
        for record in self:
            if not record.register_id:
                record.conforming_tests = 0
                record.total_tests = 0
                record.conformity_rate = 0.0
                continue

            tests = self.env['cimprod.quality.test'].search([
                ('register_id', '=', record.register_id.id),
            ])

            total = len(tests)
            conforming = len(tests.filtered(lambda t: t.result == 'conforming'))

            record.total_tests = total
            record.conforming_tests = conforming
            record.conformity_rate = (conforming * 100.0 / total) if total > 0 else 0.0

    @api.depends('conformity_rate')
    def _compute_grade(self):
        for record in self:
            rate = record.conformity_rate
            if rate >= 95:
                record.quality_grade = 'excellent'
            elif rate >= 85:
                record.quality_grade = 'good'
            elif rate >= 70:
                record.quality_grade = 'acceptable'
            else:
                record.quality_grade = 'poor'

    @api.depends('register_id')
    def _compute_failures(self):
        for record in self:
            if not record.register_id:
                record.critical_failures = 0
                record.major_failures = 0
                continue

            tests = self.env['cimprod.quality.test'].search([
                ('register_id', '=', record.register_id.id),
                ('result', '=', 'non_conforming'),
            ])

            record.critical_failures = len(tests.filtered(lambda t: t.measured_value < (t.lower_spec or 0) * 0.95))
            record.major_failures = len(tests) - record.critical_failures

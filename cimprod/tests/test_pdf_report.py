"""PDF report generation smoke tests."""
from odoo.tests.common import TransactionCase


class TestPdfReport(TransactionCase):
    """Smoke test: PDF generates and is > 50 kB."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={'mail_create_nolog': True})

        cls.line1 = cls.env['cimprod.production.line'].create({
            'name': 'Ligne 1',
            'code': 'L1',
        })

        cls.shift_night = cls.env['cimprod.shift'].create({
            'name': 'Nuit',
            'code': 'N',
            'time_start': 22.0,
            'time_end': 6.0,
            'duration_h': 8.0,
        })

        cls.zone_cru = cls.env['cimprod.production.zone'].create({
            'name': 'Cru',
            'code': 'cru',
            'line_id': cls.line1.id,
        })

        cls.equipment = cls.env['cimprod.production.equipment'].create({
            'name': 'BC1',
            'tech_code': 'BC1',
            'equipment_type': 'crusher',
            'zone_id': cls.zone_cru.id,
            'nominal_rate_tph': 50.0,
        })

        cls.product = cls.env['product.product'].create({
            'name': 'CPJ42.5',
            'quality_tier': 'R',
        })

        cls.stop_reason_ap = cls.env['cimprod.stop.reason'].create({
            'code': 'AP',
            'name': 'Arrêt Programmé',
            'name_en': 'Scheduled Stop',
            'category': 'planned',
        })

        cls.group_a = cls.env['cimprod.shift.group'].create({
            'name': 'Groupe A',
            'code': 'A',
            'line_id': cls.line1.id,
        })

        cls.chef = cls.env['hr.employee'].create({
            'name': 'Chef de Poste',
        })

        cls.register = cls.env['cimprod.shift.register'].create({
            'line_id': cls.line1.id,
            'shift_id': cls.shift_night.id,
            'date': '2024-01-01',
            'group_id': cls.group_a.id,
            'chef_poste_id': cls.chef.id,
        })

    def test_pdf_report_generates(self):
        """PDF report can be generated for a shift register."""
        # Setup register with data
        self.env['cimprod.shift.production'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'product_id': self.product.id,
            'running_hours': 7.0,
            'stop_hours': 1.0,
            'quantity_produced_t': 350.0,
        })

        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': __import__('datetime').datetime(2024, 1, 1, 11, 0),
            'date_end': __import__('datetime').datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        self.register.action_start()
        self.register.action_submit()
        self.register.action_validate()

        # Generate PDF
        self.register.action_generate_shift_report()

        # Check that PDF attachment was created
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', 'cimprod.shift.register'),
            ('res_id', '=', self.register.id),
            ('filetype', '=', 'application/pdf'),
        ])

        self.assertTrue(len(attachments) > 0, "PDF attachment should be created")

    def test_pdf_report_size(self):
        """Generated PDF should have reasonable size (> 20 kB)."""
        self.env['cimprod.shift.production'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'product_id': self.product.id,
            'running_hours': 8.0,
            'stop_hours': 0.0,
            'quantity_produced_t': 400.0,
        })

        self.register.action_start()
        self.register.action_submit()
        self.register.action_validate()
        self.register.action_generate_shift_report()

        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', 'cimprod.shift.register'),
            ('res_id', '=', self.register.id),
        ], order='create_date desc', limit=1)

        self.assertTrue(len(attachments) > 0)
        if attachments:
            # PDF size should be at least 20 kB (wkhtmltopdf output)
            pdf_data = attachments[0].datas
            if pdf_data:
                import base64
                size_kb = len(base64.b64decode(pdf_data)) / 1024
                self.assertGreater(size_kb, 20, f"PDF size {size_kb}KB should be > 20KB")


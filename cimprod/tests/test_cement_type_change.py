"""Cement-type change validation — R→N allowed, N→R forbidden."""
from datetime import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestCementTypeChange(TransactionCase):
    """R→N passes, N→R raises ValidationError."""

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
        })

        cls.product_regular = cls.env['product.product'].create({
            'name': 'CPJ42.5 (Régulier)',
            'quality_tier': 'R',
        })

        cls.product_noble = cls.env['product.product'].create({
            'name': 'CEM I 52.5 (Noble)',
            'quality_tier': 'N',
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

    def test_vr004_regular_to_noble_allowed(self):
        """R→N change (cheap to premium) is allowed."""
        event = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'cement_change',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'previous_product_id': self.product_regular.id,
            'new_product_id': self.product_noble.id,
            'final_quantity_before_change_t': 50.0,
        })

        self.assertIsNotNone(event.id)
        self.assertEqual(event.previous_product_id, self.product_regular)
        self.assertEqual(event.new_product_id, self.product_noble)

    def test_vr004_noble_to_regular_forbidden(self):
        """N→R change (premium to cheap) is forbidden."""
        with self.assertRaises(ValidationError) as ctx:
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'cement_change',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'previous_product_id': self.product_noble.id,
                'new_product_id': self.product_regular.id,
                'final_quantity_before_change_t': 50.0,
            })

        # Verify error message mentions the forbidden direction
        self.assertIn('interdit', str(ctx.exception).lower())

    def test_vr004_cement_change_requires_quantity(self):
        """Cement change must record final_quantity_before_change_t > 0."""
        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'cement_change',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'previous_product_id': self.product_regular.id,
                'new_product_id': self.product_noble.id,
                'final_quantity_before_change_t': 0.0,  # INVALID
            })


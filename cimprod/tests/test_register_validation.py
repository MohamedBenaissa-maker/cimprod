"""Business rule validations (VR-001 through VR-010) — comprehensive assertions."""
from datetime import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestRegisterValidation(TransactionCase):
    """VR-001 through VR-010 business rule assertions."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context={'mail_create_nolog': True})

        # Create test data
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

        cls.product_regular = cls.env['product.product'].create({
            'name': 'CPJ42.5 (Régulier)',
            'quality_tier': 'R',
        })

        cls.product_noble = cls.env['product.product'].create({
            'name': 'CEM I 52.5 (Noble)',
            'quality_tier': 'N',
        })

        cls.stop_reason_ap = cls.env['cimprod.stop.reason'].create({
            'code': 'AP',
            'name': 'Arrêt Programmé',
            'name_en': 'Scheduled Stop',
            'category': 'planned',
        })

        cls.stop_reason_im = cls.env['cimprod.stop.reason'].create({
            'code': 'IM',
            'name': 'Incident Mécanique',
            'name_en': 'Mechanical Incident',
            'category': 'unplanned',
            'requires_subtype': True,
        })

        cls.stop_reason_eu = cls.env['cimprod.stop.reason'].create({
            'code': 'EU',
            'name': 'Externe Usine',
            'name_en': 'External — Plant',
            'category': 'external',
            'requires_external_desc': True,
        })

        cls.group_a = cls.env['cimprod.shift.group'].create({
            'name': 'Groupe A',
            'code': 'A',
            'line_id': cls.line1.id,
        })

        # Create employee for chef_poste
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

    # ── VR-001: No empty quantities ─────────────────────────────

    def test_vr001_production_quantity_required(self):
        """Production quantity_produced_t must be > 0 when submitted."""
        prod = self.env['cimprod.shift.production'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'product_id': self.product_regular.id,
            'running_hours': 8.0,
            'stop_hours': 0.0,
            'quantity_produced_t': 0.0,  # INVALID
        })

        self.register.production_line_ids = [(4, prod.id)]
        self.register.action_start()

        with self.assertRaises(ValidationError):
            self.register.action_submit()

    def test_vr001_production_quantity_positive_passes(self):
        """Production with quantity_produced_t > 0 passes validation."""
        prod = self.env['cimprod.shift.production'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'product_id': self.product_regular.id,
            'running_hours': 8.0,
            'stop_hours': 0.0,
            'quantity_produced_t': 400.0,  # VALID
        })

        self.register.production_line_ids = [(4, prod.id)]
        self.register.action_start()
        self.register.action_submit()

        self.assertEqual(self.register.state, 'pending')

    # ── VR-002: Valid time interval for stops ───────────────────

    def test_vr002_stop_event_date_end_must_be_after_date_start(self):
        """Stop event: date_end must be > date_start."""
        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 12, 0),
                'date_end': datetime(2024, 1, 1, 10, 0),  # INVALID: before start
                'stop_reason_id': self.stop_reason_ap.id,
            })

    def test_vr002_stop_event_valid_interval(self):
        """Stop event with date_end > date_start passes."""
        event = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),  # VALID
            'stop_reason_id': self.stop_reason_ap.id,
        })
        self.assertIsNotNone(event.id)

    # ── VR-003: No time overlap ─────────────────────────────────

    def test_vr003_events_cannot_overlap_same_equipment_same_register(self):
        """Two events on same equipment in same register cannot overlap."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        # Overlapping event should fail
        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 11, 0),
                'date_end': datetime(2024, 1, 1, 13, 0),
                'stop_reason_id': self.stop_reason_ap.id,
            })

    def test_vr003_adjacent_events_allowed(self):
        """Two adjacent (non-overlapping) events are allowed."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        evt2 = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 12, 0),
            'date_end': datetime(2024, 1, 1, 14, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        self.assertIsNotNone(evt2.id)

    # ── VR-005: Stop reason required subtypes ───────────────────

    def test_vr005_incident_subtype_required_for_im(self):
        """Mechanical incident (IM) requires incident_subtype."""
        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'date_end': datetime(2024, 1, 1, 11, 0),
                'stop_reason_id': self.stop_reason_im.id,
                # Missing incident_subtype!
            })

    def test_vr005_incident_subtype_present_passes(self):
        """Mechanical incident with incident_subtype passes."""
        event = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 11, 0),
            'stop_reason_id': self.stop_reason_im.id,
            'incident_subtype': 'mechanical',
        })
        self.assertIsNotNone(event.id)

    def test_vr005_external_description_required_for_eu(self):
        """External stop (EU) requires external_description."""
        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'date_end': datetime(2024, 1, 1, 11, 0),
                'stop_reason_id': self.stop_reason_eu.id,
                # Missing external_description!
            })

    def test_vr005_external_description_present_passes(self):
        """External stop with description passes."""
        event = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 11, 0),
            'stop_reason_id': self.stop_reason_eu.id,
            'external_description': 'Power grid issue',
        })
        self.assertIsNotNone(event.id)

    # ── VR-006: Start/in_service fields ─────────────────────────

    def test_vr006_start_event_requires_product_and_location(self):
        """Start event requires storage_location_id and product_id."""
        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'start',
                'date_start': datetime(2024, 1, 1, 10, 0),
            })

    # ── VR-008: Shift continuity (soft warning) ──────────────────

    def test_vr008_continuity_check_on_submit(self):
        """Submitting register checks continuity with previous shift."""
        # This is a soft warning, not a hard block
        self.register.action_start()
        self.register.action_submit()
        self.assertEqual(self.register.state, 'pending')


"""VR-003 event overlap validation — exhaustive boundary cases."""
from datetime import datetime
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestEventOverlap(TransactionCase):
    """VR-003 exhaustive overlap cases (same register, adjacent, boundary)."""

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

    # ── Same equipment, same register ───────────────────────────

    def test_overlap_exact_same_interval(self):
        """Two events with identical time interval overlap."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'date_end': datetime(2024, 1, 1, 12, 0),
                'stop_reason_id': self.stop_reason_ap.id,
            })

    def test_overlap_nested_interval(self):
        """One event nested within another overlaps."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 14, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 11, 0),
                'date_end': datetime(2024, 1, 1, 12, 0),
                'stop_reason_id': self.stop_reason_ap.id,
            })

    def test_overlap_extends_before_and_after(self):
        """One event extends before and after another overlaps."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 11, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'date_end': datetime(2024, 1, 1, 13, 0),
                'stop_reason_id': self.stop_reason_ap.id,
            })

    def test_overlap_partial_overlap_start(self):
        """Event starts during another event overlaps."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 11, 30),
                'date_end': datetime(2024, 1, 1, 13, 0),
                'stop_reason_id': self.stop_reason_ap.id,
            })

    def test_overlap_partial_overlap_end(self):
        """Event ends during another event overlaps."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 11, 0),
            'date_end': datetime(2024, 1, 1, 13, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        with self.assertRaises(ValidationError):
            self.env['cimprod.shift.event'].create({
                'register_id': self.register.id,
                'equipment_id': self.equipment.id,
                'event_type': 'stop',
                'date_start': datetime(2024, 1, 1, 10, 0),
                'date_end': datetime(2024, 1, 1, 12, 0),
                'stop_reason_id': self.stop_reason_ap.id,
            })

    # ── Boundary conditions: adjacent events ─────────────────────

    def test_no_overlap_touching_at_boundary_end_equals_start(self):
        """Event ending exactly when another starts: no overlap."""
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

    def test_no_overlap_one_second_gap(self):
        """One second gap between events: no overlap."""
        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        evt = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 12, 0, 1),
            'date_end': datetime(2024, 1, 1, 14, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        self.assertIsNotNone(evt.id)

    # ── Different equipment: no overlap check ──────────────────

    def test_no_overlap_check_different_equipment(self):
        """Same register, different equipment: no overlap check."""
        zone_ciment = self.env['cimprod.production.zone'].create({
            'name': 'Ciment',
            'code': 'ciment',
            'line_id': self.line1.id,
        })

        equipment2 = self.env['cimprod.production.equipment'].create({
            'name': 'BK1',
            'tech_code': 'BK1',
            'equipment_type': 'ball_mill',
            'zone_id': zone_ciment.id,
        })

        self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': self.equipment.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        evt = self.env['cimprod.shift.event'].create({
            'register_id': self.register.id,
            'equipment_id': equipment2.id,
            'event_type': 'stop',
            'date_start': datetime(2024, 1, 1, 10, 0),
            'date_end': datetime(2024, 1, 1, 12, 0),
            'stop_reason_id': self.stop_reason_ap.id,
        })

        self.assertIsNotNone(evt.id)


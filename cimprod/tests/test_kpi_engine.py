"""KPI engine tests — numeric OEE assertions against hand-computed fixtures (§15)."""
from datetime import datetime
from unittest.mock import MagicMock
from odoo.tests.common import TransactionCase
from odoo.addons.cimprod.services import kpi_engine as kpi  # type: ignore[import]


def _make_stop_event(duration_min, category):
    """Build a minimal mock shift event representing one stop."""
    evt = MagicMock()
    evt.event_type = 'stop'
    evt.duration_minutes = duration_min
    reason = MagicMock()
    reason.category = category
    evt.stop_reason_id = reason
    return evt


def _make_production_line(running_h, qty_t, nominal_tph):
    """Build a minimal mock production line."""
    line = MagicMock()
    line.running_hours = running_h
    line.quantity_produced_t = qty_t
    equip = MagicMock()
    equip.nominal_rate_tph = nominal_tph
    equip.id = 1
    line.equipment_id = equip
    return line


def _make_register(shift_duration_h=8.0, stop_events=None, prod_lines=None):
    """Assemble a mock cimprod.shift.register with configurable sub-records."""
    reg = MagicMock()
    shift = MagicMock()
    shift.duration_h = shift_duration_h
    reg.shift_id = shift
    reg.time_start = datetime(2024, 1, 1, 6, 0)
    reg.time_end = datetime(2024, 1, 1, 14, 0)
    reg.event_ids = MagicMock()
    reg.event_ids.filtered = lambda f: [e for e in (stop_events or []) if f(e)]
    reg.production_line_ids = MagicMock()
    reg.production_line_ids.filtered = lambda f: [p for p in (prod_lines or []) if f(p)]
    reg.production_line_ids.mapped = lambda attr: [
        getattr(p, attr) for p in (prod_lines or [])
    ]
    return reg


class TestKpiEngine(TransactionCase):
    """Numeric OEE assertions against hand-computed fixtures."""

    # ── Availability ─────────────────────────────────────────────

    def test_availability_no_stops(self):
        """No stops → availability = 1.0."""
        reg = _make_register(shift_duration_h=8.0, stop_events=[])
        self.assertAlmostEqual(kpi.compute_availability(reg), 1.0)

    def test_availability_one_unplanned_stop_2h(self):
        """2 h unplanned on 8 h shift → (8-2)/8 = 0.75."""
        stops = [_make_stop_event(120, 'unplanned')]
        reg = _make_register(8.0, stop_events=stops)
        self.assertAlmostEqual(kpi.compute_availability(reg), 0.75)

    def test_availability_planned_stop_does_not_reduce_availability(self):
        """Planned stop (AP) reduces planned time, not availability numerator."""
        # 1 h planned + 1 h unplanned on 8 h shift
        # Planned time = 8 - 1 = 7 h; unplanned = 1 h → (7-1)/7 ≈ 0.857
        stops = [
            _make_stop_event(60, 'planned'),
            _make_stop_event(60, 'unplanned'),
        ]
        reg = _make_register(8.0, stop_events=stops)
        expected = (7.0 - 1.0) / 7.0
        self.assertAlmostEqual(kpi.compute_availability(reg), expected, places=5)

    def test_availability_clamps_to_zero(self):
        """Downtime ≥ planned time clamps to 0, never negative."""
        stops = [_make_stop_event(600, 'unplanned')]  # 10 h on 8 h shift
        reg = _make_register(8.0, stop_events=stops)
        self.assertEqual(kpi.compute_availability(reg), 0.0)

    def test_availability_all_planned_stops(self):
        """All planned stops → planned time shrinks but availability stays 1.0."""
        stops = [_make_stop_event(120, 'planned')]  # 2 h planned
        reg = _make_register(8.0, stop_events=stops)
        # planned time = 6 h, unplanned = 0 → 6/6 = 1.0
        self.assertAlmostEqual(kpi.compute_availability(reg), 1.0)

    def test_availability_external_stop_reduces(self):
        """External stops (EU/EA) count as unplanned downtime."""
        stops = [_make_stop_event(240, 'external')]  # 4 h external
        reg = _make_register(8.0, stop_events=stops)
        self.assertAlmostEqual(kpi.compute_availability(reg), 0.5)

    def test_availability_operational_stop_reduces(self):
        """Operational stops (ArrP, SP) count as unplanned downtime."""
        stops = [_make_stop_event(96, 'operational')]  # 1.6 h
        reg = _make_register(8.0, stop_events=stops)
        expected = (8.0 - 1.6) / 8.0
        self.assertAlmostEqual(kpi.compute_availability(reg), expected, places=5)

    # ── Performance ──────────────────────────────────────────────

    def test_performance_no_lines(self):
        """No production lines → performance = 0.0."""
        reg = _make_register(prod_lines=[])
        self.assertEqual(kpi.compute_performance(reg), 0.0)

    def test_performance_at_nominal_rate(self):
        """Producing exactly at nominal rate → performance = 1.0."""
        lines = [_make_production_line(running_h=8.0, qty_t=400.0, nominal_tph=50.0)]
        reg = _make_register(prod_lines=lines)
        self.assertAlmostEqual(kpi.compute_performance(reg), 1.0)

    def test_performance_below_nominal(self):
        """Running at 40 t/h against 50 t/h nominal → 0.8."""
        lines = [_make_production_line(running_h=8.0, qty_t=320.0, nominal_tph=50.0)]
        reg = _make_register(prod_lines=lines)
        self.assertAlmostEqual(kpi.compute_performance(reg), 0.8)

    def test_performance_clamped_to_one(self):
        """Exceeding nominal clamps to 1.0 (quality check, not performance >100%)."""
        lines = [_make_production_line(running_h=8.0, qty_t=500.0, nominal_tph=50.0)]
        reg = _make_register(prod_lines=lines)
        self.assertAlmostEqual(kpi.compute_performance(reg), 1.0)

    def test_performance_zero_running_hours(self):
        """Zero running hours → performance = 0."""
        lines = [_make_production_line(running_h=0.0, qty_t=0.0, nominal_tph=50.0)]
        reg = _make_register(prod_lines=lines)
        self.assertEqual(kpi.compute_performance(reg), 0.0)

    def test_performance_no_nominal_rate(self):
        """No nominal rate configured → returns 1.0 (no penalty)."""
        lines = [_make_production_line(running_h=8.0, qty_t=300.0, nominal_tph=0.0)]
        reg = _make_register(prod_lines=lines)
        self.assertAlmostEqual(kpi.compute_performance(reg), 1.0)

    # ── OEE end-to-end ────────────────────────────────────────────

    def test_oee_world_class_no_stops_at_nominal(self):
        """Zero stops, running at nominal → OEE = 1.0."""
        lines = [_make_production_line(8.0, 400.0, 50.0)]
        reg = _make_register(8.0, stop_events=[], prod_lines=lines)
        avail, perf, qual, oee = kpi.compute_oee(reg)
        self.assertAlmostEqual(avail, 1.0)
        self.assertAlmostEqual(perf, 1.0)
        self.assertAlmostEqual(qual, 1.0)
        self.assertAlmostEqual(oee, 1.0)

    def test_oee_typical_cement_plant(self):
        """Typical plant: 1.5 h unplanned, 80% performance → OEE ≈ 0.656."""
        # Availability: (8 - 1.5) / 8 = 0.8125
        # Performance: 40/50 = 0.8
        # Quality: 1.0
        # OEE: 0.8125 × 0.8 × 1.0 = 0.65
        stops = [_make_stop_event(90, 'unplanned')]
        # running_hours = 8 - 1.5 = 6.5 h
        lines = [_make_production_line(6.5, 6.5 * 40.0, 50.0)]
        reg = _make_register(8.0, stop_events=stops, prod_lines=lines)
        avail, perf, qual, oee = kpi.compute_oee(reg)
        self.assertAlmostEqual(avail, 0.8125, places=4)
        self.assertAlmostEqual(perf, 0.8, places=4)
        self.assertAlmostEqual(qual, 1.0)
        self.assertAlmostEqual(oee, 0.65, places=4)

    def test_oee_zero_when_fully_stopped(self):
        """Fully stopped shift → OEE = 0."""
        stops = [_make_stop_event(480, 'unplanned')]  # 8 h = full shift
        reg = _make_register(8.0, stop_events=stops, prod_lines=[])
        _, _, _, oee = kpi.compute_oee(reg)
        self.assertEqual(oee, 0.0)

    # ── Helpers ───────────────────────────────────────────────────

    def test_minutes_to_hours(self):
        self.assertAlmostEqual(kpi._minutes_to_hours(90), 1.5)
        self.assertAlmostEqual(kpi._minutes_to_hours(0), 0.0)
        self.assertAlmostEqual(kpi._minutes_to_hours(None), 0.0)

    def test_quality_hook_returns_one(self):
        self.assertAlmostEqual(kpi._get_quality_factor(None, (None, None)), 1.0)

    # ── Downtime Pareto (unit) ─────────────────────────────────────

    def test_downtime_pareto_empty(self):
        env = MagicMock()
        env.__getitem__ = lambda self, k: MagicMock(search=lambda d: [])
        result = kpi.downtime_pareto(env)
        self.assertEqual(result, [])

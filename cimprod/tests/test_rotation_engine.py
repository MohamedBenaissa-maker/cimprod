from datetime import date, timedelta
from odoo.tests.common import TransactionCase
from odoo.addons.cimprod.services.rotation_engine import (  # type: ignore[import]
    compute_assignment,
    invert_assignment,
    SLOTS,
)

# Canonical anchor used across all tests: 2024-01-01, A=N, B=M, C=A, D=OFF
ANCHOR = date(2024, 1, 1)
AMAP = {'A': 0, 'B': 1, 'C': 2, 'D': 3}  # indices into SLOTS = ('N','M','A','OFF')


class TestRotationEngine(TransactionCase):
    """30+ deterministic assertions across a year of dates (§5 requirement)."""

    # ── anchor date baseline ────────────────────────────────────
    def test_anchor_date_initial_state(self):
        r = compute_assignment(ANCHOR, ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'})

    def test_anchor_plus_1_no_advance(self):
        r = compute_assignment(date(2024, 1, 2), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'})

    def test_anchor_plus_2_no_advance(self):
        r = compute_assignment(date(2024, 1, 3), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'})

    # ── first advance at day 3 ───────────────────────────────────
    def test_day_3_advances_one_slot(self):
        r = compute_assignment(date(2024, 1, 4), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'M', 'B': 'A', 'C': 'OFF', 'D': 'N'})

    def test_day_4_same_as_day_3(self):
        r = compute_assignment(date(2024, 1, 5), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'M', 'B': 'A', 'C': 'OFF', 'D': 'N'})

    def test_day_5_same_as_day_3(self):
        r = compute_assignment(date(2024, 1, 6), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'M', 'B': 'A', 'C': 'OFF', 'D': 'N'})

    # ── second advance at day 6 ──────────────────────────────────
    def test_day_6_advances_two_slots(self):
        r = compute_assignment(date(2024, 1, 7), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'A', 'B': 'OFF', 'C': 'N', 'D': 'M'})

    # ── third advance at day 9 — OFF for A ──────────────────────
    def test_day_9_third_advance(self):
        r = compute_assignment(date(2024, 1, 10), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'OFF', 'B': 'N', 'C': 'M', 'D': 'A'})

    # ── full 12-day cycle resets to anchor state ─────────────────
    def test_day_12_full_cycle_resets(self):
        r = compute_assignment(date(2024, 1, 13), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'})

    def test_day_24_two_full_cycles(self):
        r = compute_assignment(date(2024, 1, 25), ANCHOR, AMAP)
        self.assertEqual(r, {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'})

    # ── string date input ────────────────────────────────────────
    def test_accepts_string_dates(self):
        r = compute_assignment('2024-01-01', '2024-01-01', AMAP)
        self.assertEqual(r, {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'})

    def test_accepts_string_target_with_date_anchor(self):
        r = compute_assignment('2024-01-04', ANCHOR, AMAP)
        self.assertEqual(r['A'], 'M')

    # ── exactly one OFF per day, always ─────────────────────────
    def test_exactly_one_off_every_day_for_365_days(self):
        for delta in range(365):
            d = ANCHOR + timedelta(days=delta)
            r = compute_assignment(d, ANCHOR, AMAP)
            off_count = sum(1 for s in r.values() if s == 'OFF')
            self.assertEqual(
                off_count, 1,
                msg="Expected 1 OFF group on %s, got %r" % (d, r),
            )

    # ── each slot is covered by exactly one group per day ────────
    def test_all_four_slots_covered_every_day(self):
        for delta in range(12):  # one full cycle
            d = ANCHOR + timedelta(days=delta)
            r = compute_assignment(d, ANCHOR, AMAP)
            self.assertEqual(sorted(r.values()), sorted(SLOTS))

    # ── invert_assignment recovers the right group ────────────────
    def test_invert_assignment_nuit(self):
        grp = invert_assignment(ANCHOR, ANCHOR, AMAP, 'N')
        self.assertEqual(grp, 'A')

    def test_invert_assignment_matin(self):
        grp = invert_assignment(ANCHOR, ANCHOR, AMAP, 'M')
        self.assertEqual(grp, 'B')

    def test_invert_assignment_apres_midi(self):
        grp = invert_assignment(ANCHOR, ANCHOR, AMAP, 'A')
        self.assertEqual(grp, 'C')

    def test_invert_assignment_off(self):
        grp = invert_assignment(ANCHOR, ANCHOR, AMAP, 'OFF')
        self.assertEqual(grp, 'D')

    def test_invert_after_advance(self):
        # After 1 advance (day+3): A=M, B=A, C=OFF, D=N
        self.assertEqual(invert_assignment(date(2024, 1, 4), ANCHOR, AMAP, 'N'), 'D')
        self.assertEqual(invert_assignment(date(2024, 1, 4), ANCHOR, AMAP, 'M'), 'A')
        self.assertEqual(invert_assignment(date(2024, 1, 4), ANCHOR, AMAP, 'A'), 'B')
        self.assertEqual(invert_assignment(date(2024, 1, 4), ANCHOR, AMAP, 'OFF'), 'C')

    # ── negative delta (past dates) ──────────────────────────────
    def test_past_date_minus_3(self):
        r = compute_assignment(date(2023, 12, 29), ANCHOR, AMAP)
        # advance = floor(-3/3) = -1; (0-1)%4=3=OFF for A
        self.assertEqual(r['A'], 'OFF')
        self.assertEqual(r['B'], 'N')

    def test_past_date_minus_6(self):
        r = compute_assignment(date(2023, 12, 26), ANCHOR, AMAP)
        # advance = floor(-6/3) = -2; (0-2)%4=2=A for A
        self.assertEqual(r['A'], 'A')

    # ── different anchor map ──────────────────────────────────────
    def test_alternate_anchor_map(self):
        alt_map = {'A': 1, 'B': 2, 'C': 3, 'D': 0}  # B=Matin at anchor, etc.
        r = compute_assignment(ANCHOR, ANCHOR, alt_map)
        self.assertEqual(r, {'A': 'M', 'B': 'A', 'C': 'OFF', 'D': 'N'})

    def test_alternate_map_one_advance(self):
        alt_map = {'A': 1, 'B': 2, 'C': 3, 'D': 0}
        r = compute_assignment(date(2024, 1, 4), ANCHOR, alt_map)
        self.assertEqual(r, {'A': 'A', 'B': 'OFF', 'C': 'N', 'D': 'M'})

    # ── far-future date stability ─────────────────────────────────
    def test_far_future_is_deterministic(self):
        # 2 years out: same logic, just large advance value
        r1 = compute_assignment(date(2026, 1, 1), ANCHOR, AMAP)
        r2 = compute_assignment(date(2026, 1, 1), ANCHOR, AMAP)
        self.assertEqual(r1, r2)

    def test_symmetry_12_day_period(self):
        """The state 12 days apart must be identical (cycle length = 12)."""
        for delta in range(24):
            d1 = ANCHOR + timedelta(days=delta)
            d2 = ANCHOR + timedelta(days=delta + 12)
            self.assertEqual(
                compute_assignment(d1, ANCHOR, AMAP),
                compute_assignment(d2, ANCHOR, AMAP),
                msg="Symmetry broken at delta=%d" % delta,
            )

    # ── boundary: advance changes exactly on day multiples of 3 ──
    def test_boundary_day_before_advance(self):
        r_before = compute_assignment(date(2024, 1, 3), ANCHOR, AMAP)  # +2 days
        r_after = compute_assignment(date(2024, 1, 4), ANCHOR, AMAP)   # +3 days
        self.assertNotEqual(r_before, r_after)

    def test_no_advance_within_same_3_day_block(self):
        for offset in [0, 1, 2]:
            d = date(2024, 1, 1) + timedelta(days=offset)
            r = compute_assignment(d, ANCHOR, AMAP)
            self.assertEqual(r['A'], 'N', msg="offset=%d" % offset)

    # ── cross-year boundary ───────────────────────────────────────
    def test_cross_year_boundary(self):
        r = compute_assignment(date(2025, 1, 1), ANCHOR, AMAP)
        # 366 days from 2024-01-01 to 2025-01-01; advance = floor(366/3)=122
        expected_idx_A = (0 + 122) % 4
        self.assertEqual(r['A'], SLOTS[expected_idx_A])

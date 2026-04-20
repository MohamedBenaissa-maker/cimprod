"""KPI Engine — ISA-95 / Nakajima OEE for cement production.

Formulas (§6):
  Availability = (Planned Production Time - Unplanned Downtime) / Planned Production Time
  Performance  = Actual TPH / Nominal TPH
  Quality      = _get_quality_factor(equipment, date_range)   # 1.0 until lab data
  OEE          = Availability × Performance × Quality

Planned Production Time = shift_duration_h − AP_hours − PM_hours
Unplanned Downtime      = stops with category in {unplanned, operational, external}

MTBF = Run Time / Failure Count  (30-day rolling window)
MTTR = Total Repair Time / Failure Count  (30-day rolling window)
"""

from datetime import datetime, timedelta
from odoo import fields as odoo_fields

# Stop categories that reduce Availability
UNPLANNED_CATEGORIES = frozenset(['unplanned', 'operational', 'external'])
PLANNED_CATEGORIES = frozenset(['planned'])


# ── helpers ──────────────────────────────────────────────────────────────────

def _stop_events(register):
    return register.event_ids.filtered(lambda e: e.event_type == 'stop')


def _minutes_to_hours(minutes):
    return (minutes or 0.0) / 60.0


# ── Availability ─────────────────────────────────────────────────────────────

def compute_availability(register):
    """Return availability ∈ [0, 1] for a shift register.

    Planned Production Time = shift duration − planned stops (AP + PM).
    Unplanned Downtime      = stops with category ∈ {unplanned, operational, external}.
    """
    shift_h = register.shift_id.duration_h if register.shift_id else 8.0
    planned_h = shift_h

    stops = _stop_events(register)
    for evt in stops:
        cat = evt.stop_reason_id.category if evt.stop_reason_id else ''
        if cat in PLANNED_CATEGORIES:
            planned_h -= _minutes_to_hours(evt.duration_minutes)

    planned_h = max(planned_h, 0.0)
    if planned_h == 0.0:
        return 0.0

    unplanned_h = sum(
        _minutes_to_hours(e.duration_minutes)
        for e in stops
        if e.stop_reason_id and e.stop_reason_id.category in UNPLANNED_CATEGORIES
    )
    availability = (planned_h - unplanned_h) / planned_h
    return max(0.0, min(1.0, availability))


# ── Performance ──────────────────────────────────────────────────────────────

def compute_performance(register, equipment_id=None):
    """Return performance ∈ [0, 1] for a register, optionally filtered to one equipment.

    Performance = Actual TPH / Nominal TPH.
    If no nominal rate is configured, returns 1.0 (no penalty).
    """
    prod_lines = register.production_line_ids
    if equipment_id is not None:
        prod_lines = prod_lines.filtered(lambda p: p.equipment_id.id == equipment_id)

    if not prod_lines:
        return 0.0

    total_running_h = sum(prod_lines.mapped('running_hours'))
    total_qty_t = sum(prod_lines.mapped('quantity_produced_t'))

    if total_running_h <= 0.0:
        return 0.0

    actual_tph = total_qty_t / total_running_h

    # Weight-average nominal rate across equipment in this subset
    nominal_tph = 0.0
    weight = 0.0
    for line in prod_lines:
        nr = line.equipment_id.nominal_rate_tph or 0.0
        if nr > 0:
            nominal_tph += nr * line.running_hours
            weight += line.running_hours

    if weight == 0.0 or nominal_tph == 0.0:
        return 1.0  # no reference configured

    nominal_tph /= weight
    performance = actual_tph / nominal_tph
    return max(0.0, min(1.0, performance))


# ── Quality ───────────────────────────────────────────────────────────────────

def _get_quality_factor(_equipment_id, _date_range):
    """Hook for future lab-data integration (free lime, fineness, SO₃).

    Returns 1.0 until lab results are wired in.  The signature is intentionally
    kept so callers don't need to change when the real implementation arrives.
    """
    return 1.0


# ── OEE ──────────────────────────────────────────────────────────────────────

def compute_oee(register, equipment_id=None):
    """Return (availability, performance, quality, oee) for a shift register.

    Args:
        register:      cimprod.shift.register recordset (single record).
        equipment_id:  optional int — restrict performance to one equipment.

    Returns:
        (float, float, float, float)
    """
    availability = compute_availability(register)
    performance = compute_performance(register, equipment_id)
    quality = _get_quality_factor(
        equipment_id,
        (register.time_start, register.time_end),
    )
    oee = availability * performance * quality
    return availability, performance, quality, oee


# ── MTBF / MTTR ──────────────────────────────────────────────────────────────

def compute_mtbf(equipment, env, days=30):
    """MTBF = Run Time / Number of unplanned failures over a rolling window.

    When there are no failures the function returns days×24 hours (very high MTBF).
    """
    date_from = datetime.now() - timedelta(days=days)
    unplanned_stops = env['cimprod.shift.event'].search([
        ('equipment_id', '=', equipment.id),
        ('event_type', '=', 'stop'),
        ('date_start', '>=', odoo_fields.Datetime.to_string(date_from)),
        ('stop_reason_id.category', 'in', list(UNPLANNED_CATEGORIES)),
    ])
    failure_count = len(unplanned_stops)
    if failure_count == 0:
        return float(days * 24)

    total_stop_h = sum(_minutes_to_hours(e.duration_minutes) for e in unplanned_stops)
    run_h = max(0.0, days * 24.0 - total_stop_h)
    return run_h / failure_count


def compute_mttr(equipment, env, days=30):
    """MTTR = Total Repair Time / Number of unplanned failures over a rolling window."""
    date_from = datetime.now() - timedelta(days=days)
    unplanned_stops = env['cimprod.shift.event'].search([
        ('equipment_id', '=', equipment.id),
        ('event_type', '=', 'stop'),
        ('date_start', '>=', odoo_fields.Datetime.to_string(date_from)),
        ('stop_reason_id.category', 'in', list(UNPLANNED_CATEGORIES)),
    ])
    failure_count = len(unplanned_stops)
    if failure_count == 0:
        return 0.0

    total_repair_h = sum(_minutes_to_hours(e.duration_minutes) for e in unplanned_stops)
    return total_repair_h / failure_count


# ── Downtime Pareto ───────────────────────────────────────────────────────────

def downtime_pareto(env, line_id=None, date_from=None, date_to=None):
    """Return [(stop_reason_code, total_hours), …] sorted descending by hours.

    Suitable for rendering a Pareto chart.  All arguments are optional;
    omitting them returns plant-wide data for all time.
    """
    domain = [('event_type', '=', 'stop')]
    if line_id:
        domain.append(('register_id.line_id', '=', line_id))
    if date_from:
        date_from_str = (
            odoo_fields.Datetime.to_string(date_from)
            if not isinstance(date_from, str) else date_from
        )
        domain.append(('date_start', '>=', date_from_str))
    if date_to:
        date_to_str = (
            odoo_fields.Datetime.to_string(date_to)
            if not isinstance(date_to, str) else date_to
        )
        domain.append(('date_start', '<=', date_to_str))

    events = env['cimprod.shift.event'].search(domain)
    bucket = {}
    for evt in events:
        code = evt.stop_reason_id.code if evt.stop_reason_id else 'INCONNU'
        bucket[code] = bucket.get(code, 0.0) + _minutes_to_hours(evt.duration_minutes)

    return sorted(bucket.items(), key=lambda x: x[1], reverse=True)

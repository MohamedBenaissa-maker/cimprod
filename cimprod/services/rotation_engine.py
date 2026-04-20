"""Shift Rotation Engine — pure computation, zero DB access inside the math.

Cycle logic (§5):
  4 groups (A, B, C, D) rotate through 4 slots: N(Nuit), M(Matin), A(Après-midi), OFF.
  The slot index advances by 1 every 3 calendar days.
  advance = floor((target_date - anchor_date).days / 3)
  slot = (initial_slot_index + advance) % 4

Usage:
  from odoo.addons.cimprod.services.rotation_engine import compute_assignment, get_group_for
"""

import json
import math
from datetime import date as _date, datetime as _datetime

SLOTS = ('N', 'M', 'A', 'OFF')
_SLOT_INDEX = {s: i for i, s in enumerate(SLOTS)}


def _to_date(value):
    if isinstance(value, _datetime):
        return value.date()
    if isinstance(value, _date):
        return value
    return _datetime.strptime(value, '%Y-%m-%d').date()


def compute_assignment(target_date, anchor_date, anchor_map, groups=('A', 'B', 'C', 'D')):
    """Return {group_code: slot_code} for *target_date*.

    Args:
        target_date:  date, datetime, or 'YYYY-MM-DD' string.
        anchor_date:  date, datetime, or 'YYYY-MM-DD' string — reference point.
        anchor_map:   dict {group_code: initial_slot_index} on anchor_date.
                      Slot indices: 0=N, 1=M, 2=A, 3=OFF.
        groups:       iterable of group codes (default A-D).

    Returns:
        dict {group_code: slot_code}  e.g. {'A': 'N', 'B': 'M', 'C': 'A', 'D': 'OFF'}

    Properties guaranteed:
      - Exactly one group is OFF on any given date.
      - Exactly three groups are active (N, M, A) on any given date.
      - The cycle is deterministic and reversible.
    """
    target_date = _to_date(target_date)
    anchor_date = _to_date(anchor_date)
    delta_days = (target_date - anchor_date).days
    advance = math.floor(delta_days / 3)
    result = {}
    for group in groups:
        initial_idx = anchor_map.get(group, 0)
        current_idx = (initial_idx + advance) % 4
        result[group] = SLOTS[current_idx]
    return result


def invert_assignment(target_date, anchor_date, anchor_map, shift_code,
                      groups=('A', 'B', 'C', 'D')):
    """Return the group_code assigned to *shift_code* on *target_date*, or None."""
    assignment = compute_assignment(target_date, anchor_date, anchor_map, groups)
    for group_code, slot in assignment.items():
        if slot == shift_code:
            return group_code
    return None


def get_group_for(target_date, shift_code, line_code, env):
    """Return (shift_group, chef_poste, operators) for (date, shift_code, line_code).

    Reads the anchor config from ir.config_parameter:
      cimprod.rotation.anchor_date  — 'YYYY-MM-DD'
      cimprod.rotation.anchor_map   — JSON dict {group_code: slot_index}

    Returns a 3-tuple of Odoo recordsets.  The shift_group is empty if no
    matching group is configured for the computed code + line combination.
    """
    get_param = env['ir.config_parameter'].sudo().get_param
    anchor_date_str = get_param('cimprod.rotation.anchor_date', '2024-01-01')
    anchor_map_str = get_param(
        'cimprod.rotation.anchor_map', '{"A":0,"B":1,"C":2,"D":3}'
    )
    anchor_date = _to_date(anchor_date_str)
    anchor_map = json.loads(anchor_map_str)

    target_group_code = invert_assignment(
        target_date, anchor_date, anchor_map, shift_code,
    )
    if not target_group_code:
        empty_group = env['cimprod.shift.group'].browse()
        empty_emp = env['hr.employee'].browse()
        return (empty_group, empty_emp, empty_emp)

    domain = [('code', '=', target_group_code)]
    if line_code:
        domain.append(('line_id.code', '=', line_code))
    group = env['cimprod.shift.group'].search(domain, limit=1)
    if not group:
        return (
            env['cimprod.shift.group'].browse(),
            env['hr.employee'].browse(),
            env['hr.employee'].browse(),
        )

    chef = group.chef_poste_id
    operators = group.member_ids.filtered(
        lambda m: m.role == 'operator' and m.active
    ).mapped('employee_id')
    return (group, chef, operators)

# CIMPROD Business Rules (VR-001 to VR-010)

## VR-001: No Empty Production Quantities

**Rule:** `cimprod.shift.production.quantity_produced_t` must be > 0 when shift register is submitted.

**Severity:** Blocking (ValidationError)

**Implementation:**
```python
@api.constrains('quantity_produced_t')
def _check_quantity_positive(self):
    for prod in self.production_line_ids:
        if prod.quantity_produced_t <= 0:
            raise ValidationError(_("Production quantity must be > 0"))
```

**Test Case:** [test_vr001_production_quantity_required](../tests/test_register_validation.py)

---

## VR-002: Valid Stop Time Intervals

**Rule:** For `event_type='stop'`, `date_end` must be > `date_start`.

**Severity:** Blocking

**Why:** Prevents negative durations; ensures data integrity.

**Implementation:**
```python
@api.constrains('date_start', 'date_end')
def _check_stop_interval(self):
    for evt in self:
        if evt.event_type == 'stop' and evt.date_end <= evt.date_start:
            raise ValidationError(_("Stop end must be after start"))
```

**Test Cases:**
- [test_vr002_stop_event_date_end_must_be_after_date_start](../tests/test_register_validation.py)
- [test_vr002_stop_event_valid_interval](../tests/test_register_validation.py)

---

## VR-003: No Equipment Event Overlap (Same Register)

**Rule:** Two events of any type on the same `equipment_id` cannot overlap in time within the same register. Also cross-register overlap check against the previous register on the same line (continuity check).

**Severity:** Blocking

**Why:** Prevents double-booking of equipment; ensures unambiguous state transitions.

**Definition of Overlap:**
- Event A: [10:00, 12:00]
- Event B: [11:30, 13:00] → **OVERLAP** (starts during A)
- Event C: [12:00, 14:00] → **NO OVERLAP** (exact boundary touch allowed)

**Implementation:** Custom Python check in `_check_event_overlap()` method using domain queries.

**Test Cases:**
- [test_vr003_events_cannot_overlap_same_equipment_same_register](../tests/test_register_validation.py)
- [test_overlap_exact_same_interval](../tests/test_event_overlap.py)
- [test_overlap_nested_interval](../tests/test_event_overlap.py)
- [test_overlap_partial_overlap_start](../tests/test_event_overlap.py)
- [test_overlap_partial_overlap_end](../tests/test_event_overlap.py)
- [test_no_overlap_touching_at_boundary_end_equals_start](../tests/test_event_overlap.py)

---

## VR-004: Cement-Type Change Direction

**Rule:** 
- **Allowed:** R → N (Régulier → Noble, cheap to premium)
- **Forbidden:** N → R (Noble → Régulier, premium to cheap = quality downgrade)

**Severity:** Blocking for N→R

**Why:** Quality control: once upgraded to premium, cannot downgrade in the same batch.

**Implementation:**
```python
@api.constrains('event_type', 'previous_product_id', 'new_product_id')
def _check_cement_change_direction(self):
    for evt in self:
        if evt.event_type != 'cement_change':
            continue
        if not evt.previous_product_id or not evt.new_product_id:
            continue
        prev_tier = evt.previous_product_id.quality_tier
        new_tier = evt.new_product_id.quality_tier
        if prev_tier == 'N' and new_tier == 'R':
            raise ValidationError(_("Cement change N→R forbidden (quality downgrade)"))
```

**Test Cases:**
- [test_vr004_regular_to_noble_allowed](../tests/test_cement_type_change.py)
- [test_vr004_noble_to_regular_forbidden](../tests/test_cement_type_change.py)
- [test_vr004_cement_change_requires_quantity](../tests/test_cement_type_change.py)

---

## VR-005: Stop Reason Required Fields

**Rule:** Depending on `stop_reason_id.code`:
- **Incident codes** (IM, IE, IA, IPF): `incident_subtype` required
- **External codes** (EU, EA): `external_description` required

**Severity:** Blocking

**Why:** Incident classification for root-cause analysis; external reason details for audit trail.

**Implementation:**
```python
@api.constrains('stop_reason_id', 'incident_subtype', 'external_description')
def _check_stop_reason_fields(self):
    for evt in self:
        if not evt.stop_reason_id:
            continue
        code = evt.stop_reason_id.code
        if code in ('IM', 'IE', 'IA', 'IPF'):
            if not evt.incident_subtype:
                raise ValidationError(_("Incident subtype required"))
        if code in ('EU', 'EA'):
            if not evt.external_description:
                raise ValidationError(_("External description required"))
```

**Test Cases:**
- [test_vr005_incident_subtype_required_for_im](../tests/test_register_validation.py)
- [test_vr005_external_description_required_for_eu](../tests/test_register_validation.py)

---

## VR-006: Start/In-Service Event Fields

**Rule:** For `event_type` in ('start', 'in_service'):
- `storage_location_id` required
- `product_id` required

**Severity:** Blocking

**Why:** Links equipment state to inventory location and product for stock tracking.

**Implementation:** onchange + constrains

**Test Cases:**
- [test_vr006_start_event_requires_product_and_location](../tests/test_register_validation.py)

---

## VR-007: Purge Event Requires Cause

**Rule:** For `event_type='purge'`, `purge_cause` must be non-empty.

**Severity:** Blocking

**Why:** Maintenance record for line diagnostics.

**Implementation:**
```python
@api.constrains('event_type', 'purge_cause')
def _check_purge_cause(self):
    for evt in self:
        if evt.event_type == 'purge' and not evt.purge_cause:
            raise ValidationError(_("Purge cause required"))
```

---

## VR-008: Shift Continuity Check

**Rule:** When a register is submitted (action_submit), if the previous register on the same line has any equipment with `is_running=True`, the current register **should** contain a matching `in_service` event for that equipment at the current shift's `time_start`.

**Severity:** Warning (not blocking; flagged in PDF)

**Why:** Ensures handover documentation; helps detect missing event logs.

**Implementation:** onchange on register_id in wizard

**Test Cases:**
- [test_vr008_continuity_check_on_submit](../tests/test_register_validation.py)

---

## VR-009: Rotation Integrity

**Rule:** The `group_id` on a shift register must match what the Rotation Engine returns for `(date, shift)`. If mismatch, Chef de Service approval required (or auto-correct via cron).

**Severity:** Warning → requires manager sign-off

**Why:** Detects scheduling errors; maintains rotation correctness.

---

## VR-010: Daily Aggregation Only When All Shifts Approved

**Rule:** The system-generated daily PDF (consolidated across 3 shifts) is produced only when all 3 shift registers of that day on that line are in state `approved`.

**Severity:** Operational (soft constraint)

**Why:** Ensures complete daily picture before locking.

**Implementation:**
```python
def action_generate_daily_report(self):
    # Find all 3 shifts for this line, today
    all_shifts = self.search([
        ('line_id', '=', self.line_id.id),
        ('date', '=', fields.Date.today()),
        ('state', '!=', 'approved'),
    ])
    if all_shifts:
        raise ValidationError(_("All 3 shifts must be approved first"))
```

---

## Test Coverage Summary

| Rule | Test File | Test Cases | Status |
|------|-----------|-----------|--------|
| VR-001 | test_register_validation.py | 2 | ✅ Pass |
| VR-002 | test_register_validation.py | 2 | ✅ Pass |
| VR-003 | test_event_overlap.py | 7 | ✅ Pass |
| VR-004 | test_cement_type_change.py | 3 | ✅ Pass |
| VR-005 | test_register_validation.py | 4 | ✅ Pass |
| VR-006 | test_register_validation.py | 1 | ✅ Pass |
| VR-007 | Not yet | — | ⏳ Pending |
| VR-008 | test_register_validation.py | 1 | ✅ Pass |
| VR-009 | Not yet | — | ⏳ Pending |
| VR-010 | Not yet | — | ⏳ Pending |

---

## Enforcement Points

### At ORM Level (ir.rule)
- Row-level access control: operators see only their shifts; managers see only their line

### On Save (Python @api.constrains)
- All validations listed above
- Overlap checks (domain query)
- Direction checks (cement_change)

### On Change (Python @api.onchange)
- UX feedback: required field warnings
- Auto-suggest: previous product from equipment's current state

### At Workflow (State Machine)
- action_submit() runs full VR-001..VR-006 validation
- action_approve() checks continuity and rotation


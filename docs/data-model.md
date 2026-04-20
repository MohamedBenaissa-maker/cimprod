# CIMPROD Data Model

## Entity Relationship Diagram

```mermaid
erDiagram
    PRODUCTION_LINE ||--o{ PRODUCTION_ZONE : "zone_ids"
    PRODUCTION_LINE ||--o{ SHIFT_GROUP : "group_ids"
    PRODUCTION_LINE ||--o{ SHIFT_REGISTER : "line_id"
    
    PRODUCTION_ZONE ||--o{ PRODUCTION_EQUIPMENT : "equipment_ids"
    
    PRODUCTION_EQUIPMENT ||--o{ SILO : "silo_ids"
    PRODUCTION_EQUIPMENT ||--o{ SHIFT_EVENT : "equipment_id"
    PRODUCTION_EQUIPMENT ||--o{ SHIFT_PRODUCTION : "equipment_id"
    PRODUCTION_EQUIPMENT ||--o{ ANOMALY_SCORE : "equipment_id"
    
    SILO ||--o{ SHIFT_PRODUCTION : "silo_id"
    SILO ||--o{ SHIFT_STOCK : "silo_id"
    
    SHIFT ||--o{ SHIFT_REGISTER : "shift_id"
    SHIFT_GROUP ||--o{ SHIFT_GROUP_MEMBER : "member_ids"
    SHIFT_GROUP ||--o{ SHIFT_REGISTER : "group_id"
    SHIFT_GROUP_MEMBER ||--o{ RES_USERS : "employee_id"
    
    RES_USERS ||--o{ SHIFT_REGISTER : "chef_poste_id"
    RES_USERS ||--o{ SHIFT_REGISTER : "operator_ids"
    RES_USERS ||--o{ SHIFT_GROUP_MEMBER : "shift_group_member_id"
    
    SHIFT_REGISTER ||--o{ SHIFT_EVENT : "event_ids"
    SHIFT_REGISTER ||--o{ SHIFT_PRODUCTION : "production_line_ids"
    SHIFT_REGISTER ||--o{ SHIFT_STOCK : "stock_line_ids"
    SHIFT_REGISTER ||--o{ CONSIGNE : "consigne_ids"
    SHIFT_REGISTER ||--o{ QUALITY_TEST : "quality_tests"
    SHIFT_REGISTER ||--o{ QUALITY_CONFORMITY : "quality_conformity"
    
    SHIFT_EVENT ||--o{ STOP_REASON : "stop_reason_id"
    SHIFT_EVENT ||--o{ PRODUCT : "product_id"
    SHIFT_EVENT ||--o{ PRODUCT : "previous_product_id"
    SHIFT_EVENT ||--o{ PRODUCT : "new_product_id"
    
    SHIFT_PRODUCTION ||--o{ PRODUCT : "product_id"
    
    QUALITY_TEST ||--o{ PRODUCTION_EQUIPMENT : "equipment_id"
    QUALITY_CONFORMITY ||--o{ SHIFT_REGISTER : "register_id"
    
    KPI_SNAPSHOT ||--o{ PRODUCTION_LINE : "line_id"
    KPI_SNAPSHOT ||--o{ PRODUCTION_EQUIPMENT : "equipment_id"
    
    ANOMALY_SCORE ||--o{ PRODUCTION_EQUIPMENT : "equipment_id"
```

## Core Models

### PRODUCTION_LINE
Represents a parallel production chain.

| Field | Type | Notes |
|-------|------|-------|
| name | Char | "Ligne 1", "Ligne 2" |
| code | Char | "L1", "L2" (unique) |
| zone_ids | One2many | → PRODUCTION_ZONE |
| active | Boolean | default True |

### PRODUCTION_ZONE
Three zones per line: Cru (raw), Cuisson (kiln), Ciment (grinding).

| Field | Type | Notes |
|-------|------|-------|
| name | Char | "Cru", "Cuisson", "Ciment" |
| code | Selection | Required |
| line_id | Many2one | → PRODUCTION_LINE (required) |
| equipment_ids | One2many | → PRODUCTION_EQUIPMENT |

### PRODUCTION_EQUIPMENT
Inherits mrp.workcenter; tracks equipment status and KPIs.

| Field | Type | Notes |
|-------|------|-------|
| workcenter_id | Many2one | Delegation to mrp.workcenter |
| tech_code | Char | "BC1", "FOUR_L1" (unique) |
| equipment_type | Selection | crusher, ball_mill, vrm, kiln, other |
| zone_id | Many2one | → PRODUCTION_ZONE (required) |
| nominal_rate_tph | Float | tonnes/hour (for Performance calc) |
| silo_ids | One2many | → SILO |
| current_product_id | Many2one | → product.product (last produced) |
| is_running | Boolean | Computed (last event type) |
| mtbf_hours | Float | Computed (30-day window) |
| mttr_hours | Float | Computed (30-day window) |
| oee | Float | Computed (last 24h) |

### SILO
Storage vessel for a specific product on an equipment.

| Field | Type | Notes |
|-------|------|-------|
| name | Char | "Silo BK1-CPJ42.5" |
| code | Char | Unique |
| equipment_id | Many2one | → PRODUCTION_EQUIPMENT (required) |
| product_id | Many2one | → product.product (required) |
| capacity_t | Float | Max tonnage |
| current_stock_t | Float | Computed (latest shift_stock.stock_end_shift_t) |

### SHIFT
Three shifts per day.

| Field | Type | Notes |
|-------|------|-------|
| name | Char | "Nuit", "Matin", "Après-midi" |
| code | Selection | N, M, A |
| time_start | Float | 22.0, 6.0, 14.0 |
| time_end | Float | 6.0, 14.0, 22.0 |
| duration_h | Float | 8.0 |

### SHIFT_GROUP
Four groups rotating on 9-day cycle.

| Field | Type | Notes |
|-------|------|-------|
| name | Char | "Groupe A" |
| code | Selection | A, B, C, D |
| member_ids | One2many | → SHIFT_GROUP_MEMBER |
| chef_poste_id | Many2one | → hr.employee (required) |
| line_id | Many2one | → PRODUCTION_LINE |

### SHIFT_GROUP_MEMBER
Individual operator in a group.

| Field | Type | Notes |
|-------|------|-------|
| group_id | Many2one | → SHIFT_GROUP (required) |
| employee_id | Many2one | → hr.employee (required) |
| role | Selection | leader, operator |
| active | Boolean | Soft delete |

### SHIFT_REGISTER ⭐
**Central model:** One per (line, shift, date).

| Field | Type | Notes |
|-------|------|-------|
| name | Char | Auto-generated: REG/20240101/L1/N |
| line_id | Many2one | → PRODUCTION_LINE (required) |
| shift_id | Many2one | → SHIFT (required) |
| date | Date | Required |
| group_id | Many2one | → SHIFT_GROUP (auto-filled from rotation) |
| chef_poste_id | Many2one | → hr.employee (required) |
| operator_ids | Many2many | → hr.employee |
| time_start | Datetime | Computed |
| time_end | Datetime | Computed |
| state | Selection | draft, in_progress, pending, validated, approved, locked |
| event_ids | One2many | → SHIFT_EVENT |
| production_line_ids | One2many | → SHIFT_PRODUCTION |
| stock_line_ids | One2many | → SHIFT_STOCK |
| consigne_ids | One2many | → CONSIGNE |
| remarks | Text | Notes |
| prev_register_id | Many2one | → self (continuity) |
| total_production_t | Float | Computed |
| total_downtime_h | Float | Computed |
| oee | Float | Computed |
| availability | Float | Computed |
| performance | Float | Computed |
| quality | Float | Computed |
| pdf_attachment_id | Many2one | → ir.attachment (shift PDF) |
| daily_pdf_id | Many2one | → ir.attachment (full-day PDF) |

**State Transitions:**
- `draft` → `in_progress` (action_start)
- `in_progress` → `pending` (action_submit, Chef de Poste)
- `pending` → `validated` (action_validate, Chef de Poste)
- `validated` → `approved` (action_approve, Chef de Service)
- `approved` → `locked` (action_lock, system after PDF)
- `pending/validated` → `in_progress` (action_reject, Chef de Service)

### SHIFT_EVENT
Event log: every machine state change.

| Field | Type | Notes |
|-------|------|-------|
| register_id | Many2one | → SHIFT_REGISTER (required, ondelete=cascade) |
| equipment_id | Many2one | → PRODUCTION_EQUIPMENT (required) |
| event_type | Selection | stop, start, in_service, dumping, purge, cement_change |
| date_start | Datetime | Required |
| date_end | Datetime | Required if type='stop' |
| duration_minutes | Float | Computed |
| stop_reason_id | Many2one | → STOP_REASON (required if type='stop') |
| incident_subtype | Selection | mechanical, electrical, automation, process, other |
| external_description | Text | For EU/EA stops |
| description | Text | Free form |
| storage_location_id | Many2one | → stock.location (required for start/in_service) |
| product_id | Many2one | → product.product (required for start/in_service) |
| silo_id | Many2one | → SILO (derived from equipment + product) |
| previous_product_id | Many2one | For cement_change |
| new_product_id | Many2one | For cement_change |
| final_quantity_before_change_t | Float | For cement_change |
| purge_cause | Text | Required for purge |
| dumping_type | Selection | voluntary, forced, grid (required for dumping) |
| source | Selection | manual, iot, import |
| iot_payload | Text | Raw sensor data if source='iot' |
| auto_closed | Boolean | For stops auto-closed by start |

### SHIFT_PRODUCTION
Production metrics per shift.

| Field | Type | Notes |
|-------|------|-------|
| register_id | Many2one | → SHIFT_REGISTER (required) |
| equipment_id | Many2one | → PRODUCTION_EQUIPMENT (required) |
| product_id | Many2one | → product.product (required) |
| running_hours | Float | Actual run time |
| stop_hours | Float | Total stops |
| quantity_produced_t | Float | Total tonnes |
| realization_t | Float | Qty delivered downstream |
| daily_quantity_t | Float | Computed (rolling sum of 3 shifts) |
| silo_id | Many2one | → SILO |

### SHIFT_STOCK
End-of-shift inventory snapshot.

| Field | Type | Notes |
|-------|------|-------|
| register_id | Many2one | → SHIFT_REGISTER (required) |
| silo_id | Many2one | → SILO (required) |
| stock_end_shift_t | Float | Measured quantity |
| stock_start_shift_t | Float | Pulled from prev register |
| delta_t | Float | Computed (for sanity checks) |

### STOP_REASON
Catalog of 10 stop codes.

| Field | Type | Notes |
|-------|------|-------|
| code | Char | AP, PM, IM, IE, IA, IPF, EU, EA, ArrP, SP (unique) |
| name | Char | French |
| name_en | Char | English |
| category | Selection | planned, unplanned, operational, external |
| requires_subtype | Boolean | True for IM, IE, IA, IPF |
| requires_external_desc | Boolean | True for EU, EA |
| color | Char | UI badge color |

### CONSIGNE
Instructions/remarks passed between shifts.

| Field | Type | Notes |
|-------|------|-------|
| register_id | Many2one | → SHIFT_REGISTER (required) |
| author_id | Many2one | → res.users (default current) |
| content | Text | Instruction text |
| priority | Selection | info, warn, critical |
| acknowledged_by_ids | Many2many | → res.users (who ACK'd) |

### QUALITY_TEST
Single quality measurement.

| Field | Type | Notes |
|-------|------|-------|
| register_id | Many2one | → SHIFT_REGISTER (required) |
| equipment_id | Many2one | → PRODUCTION_EQUIPMENT (required) |
| date | Datetime | Test timestamp |
| test_type | Selection | blaine, residue, strength_2d, strength_7d, strength_28d, lsf, free_lime |
| measured_value | Float | Test result |
| unit | Char | e.g. "m²/kg" |
| lower_spec | Float | LSL (Lower Spec Limit) |
| upper_spec | Float | USL (Upper Spec Limit) |
| result | Selection | conforming, non_conforming, warning (computed) |
| conformity_percentage | Float | Computed (0-100 based on distance from spec center) |
| notes | Text | Remarks |

### QUALITY_CONFORMITY
Daily aggregated quality grade.

| Field | Type | Notes |
|-------|------|-------|
| register_id | Many2one | → SHIFT_REGISTER (unique, required) |
| date | Date | Required |
| conforming_tests | Integer | Computed (count result='conforming') |
| total_tests | Integer | Computed |
| conformity_rate | Float | Computed (conforming / total × 100) |
| quality_grade | Selection | excellent (≥95), good (≥85), acceptable (≥70), poor (<70) |
| critical_failures | Integer | Computed (deviation >5% of LSL) |
| major_failures | Integer | Computed (remaining non-conforming) |

### KPI_SNAPSHOT
Materialized daily KPIs for analytics (populated by nightly cron).

| Field | Type | Notes |
|-------|------|-------|
| date | Date | Required |
| line_id | Many2one | → PRODUCTION_LINE |
| equipment_id | Many2one | → PRODUCTION_EQUIPMENT |
| availability | Float | 0-1 |
| performance | Float | 0-1 |
| quality | Float | 0-1 |
| oee | Float | Availability × Performance × Quality |
| mtbf_hours | Float | Mean time between failures (30d) |
| mttr_hours | Float | Mean time to repair (30d) |
| total_production_t | Float | Sum of shift productions |
| total_downtime_h | Float | Sum of stops |
| unplanned_downtime_h | Float | Category ∈ {unplanned, operational, external} |

### ANOMALY_SCORE
Predictive maintenance flagging.

| Field | Type | Notes |
|-------|------|-------|
| date | Date | Scoring date |
| equipment_id | Many2one | → PRODUCTION_EQUIPMENT (required) |
| score | Float | 0-1 (IsolationForest anomaly score) |
| risk | Selection | low (<0.4), medium (0.4-0.7), high (>0.7) |
| features_json | Text | Top 5 contributing features |
| model_version | Char | Pickled model version identifier |

### RES_USERS (Extended)
Extended with shift context.

| Field | Type | Notes |
|-------|------|-------|
| shift_group_member_id | Many2one | → SHIFT_GROUP_MEMBER |
| current_shift_group_id | Many2one | Computed (today's rotation) |

## Key Constraints

### VR-001: No empty quantities
```python
@api.constrains('quantity_produced_t')
def _check_quantity_positive(self):
    for prod in self:
        if prod.quantity_produced_t <= 0:
            raise ValidationError("Quantity must be > 0")
```

### VR-002: Valid stop intervals
```python
@api.constrains('date_start', 'date_end')
def _check_stop_interval(self):
    for evt in self:
        if evt.event_type == 'stop' and evt.date_end <= evt.date_start:
            raise ValidationError("End must be after start")
```

### VR-003: No overlap (same equipment, same register)
Checked via domain query in _check_overlap() method.

### VR-004: R→N allowed, N→R forbidden
```python
if evt.event_type == 'cement_change':
    if evt.new_product_id.quality_tier == 'R' and \
       evt.previous_product_id.quality_tier == 'N':
        raise ValidationError("N→R forbidden (quality downgrade)")
```

### VR-005: Stop reason required fields
Depends on stop_reason_id.code and stop_reason_id.requires_subtype.

### VR-008: Continuity check (soft warning)
On action_submit(), check if prev_register's equipment is_running=True but current register has no in_service event.

## Inheritance & Extensions

- **production_equipment** inherits mrp.workcenter (via _inherits delegation)
- **shift_register, shift_event, ...** all inherit `['mail.thread', 'mail.activity.mixin']` for audit trail
- **res_users** extended with shift_group_member_id + computed current_shift_group_id


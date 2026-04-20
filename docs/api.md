# CIMPROD API Reference

## PWA JSON-RPC API (cimprod.pwa_api)

**Base URL:** `http://localhost:8069/api/pwa/`  
**Authentication:** JWT Bearer token in Authorization header  
**Content-Type:** `application/json`

### 1. Auth Endpoints

#### POST /auth/login
Login with PIN (field-friendly, no password).

```json
{
  "jsonrpc": "2.0",
  "method": "login",
  "params": {
    "pin": "0000"
  },
  "id": 1
}
```

**Response:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "access_token": "eyJ0eXAi...",
    "refresh_token": "eyJ0eXAi...",
    "user_id": 5,
    "group_ids": [1, 2]
  },
  "id": 1
}
```

#### POST /auth/refresh
Refresh expired JWT.

```json
{
  "jsonrpc": "2.0",
  "method": "refresh",
  "params": {
    "refresh_token": "eyJ0eXAi..."
  },
  "id": 2
}
```

---

### 2. Register Endpoints

#### GET /register/current
Get today's active register for the logged-in operator.

```json
{
  "jsonrpc": "2.0",
  "method": "register.current",
  "params": {},
  "id": 3
}
```

**Response:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "id": 42,
    "name": "REG/20240115/L1/N",
    "line_id": 1,
    "shift_id": 2,
    "date": "2024-01-15",
    "state": "in_progress",
    "oee": 0.906,
    "production_t": 350.0,
    "downtime_h": 0.75
  },
  "id": 3
}
```

---

### 3. Event Endpoints

#### POST /event/create
Create a shift event (stop, start, in_service, etc.).

```json
{
  "jsonrpc": "2.0",
  "method": "event.create",
  "params": {
    "equipment_code": "BC1",
    "event_type": "stop",
    "date_start": "2024-01-15T03:45:00",
    "date_end": "2024-01-15T04:30:00",
    "stop_reason_code": "IM",
    "incident_subtype": "mechanical",
    "description": "Vibration anomaly detected"
  },
  "id": 4
}
```

**Response:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "id": 127,
    "event_type": "stop",
    "duration_minutes": 45,
    "equipment_code": "BC1"
  },
  "id": 4
}
```

---

### 4. Production Endpoints

#### POST /production/upsert
Create or update a production line record.

```json
{
  "jsonrpc": "2.0",
  "method": "production.upsert",
  "params": {
    "equipment_code": "BC1",
    "product_code": "CPJ42.5",
    "running_hours": 7.5,
    "stop_hours": 0.5,
    "quantity_produced_t": 375.0
  },
  "id": 5
}
```

---

### 5. Stock Endpoints

#### POST /stock/upsert
Update end-of-shift stock level.

```json
{
  "jsonrpc": "2.0",
  "method": "stock.upsert",
  "params": {
    "silo_code": "SILO_BK1_CPJ42.5",
    "stock_end_shift_t": 450.0
  },
  "id": 6
}
```

---

### 6. Consigne Endpoints

#### GET /consigne/list
Fetch all consignes for today's register.

```json
{
  "jsonrpc": "2.0",
  "method": "consigne.list",
  "params": {},
  "id": 7
}
```

**Response:**
```json
{
  "jsonrpc": "2.0",
  "result": [
    {
      "id": 1,
      "content": "Check bearing temperature every 2 hours",
      "priority": "warn",
      "author": "Chef Nuit",
      "acknowledged": false
    }
  ],
  "id": 7
}
```

#### POST /consigne/ack
Acknowledge a consigne.

```json
{
  "jsonrpc": "2.0",
  "method": "consigne.ack",
  "params": {
    "consigne_id": 1
  },
  "id": 8
}
```

---

### 7. Meta Endpoints

#### POST /meta/bootstrap
Fetch static data (equipments, products, silos, stop reasons) for offline caching.

```json
{
  "jsonrpc": "2.0",
  "method": "meta.bootstrap",
  "params": {},
  "id": 9
}
```

**Response:**
```json
{
  "jsonrpc": "2.0",
  "result": {
    "equipments": [
      {"code": "BC1", "name": "Crusher BC1", "zone": "Cru"},
      {"code": "VRM1", "name": "Vertical Roller Mill 1", "zone": "Cru"}
    ],
    "products": [
      {"code": "CPJ42.5", "name": "CPJ 42.5 (Regular)", "quality_tier": "R"},
      {"code": "CEM_I_52.5", "name": "CEM I 52.5 (Noble)", "quality_tier": "N"}
    ],
    "silos": [
      {"code": "SILO_BK1_CPJ", "equipment": "BK1", "product": "CPJ42.5", "capacity_t": 500}
    ],
    "stop_reasons": [
      {"code": "IM", "name": "Incident Mécanique", "requires_subtype": true},
      {"code": "AP", "name": "Arrêt Programmé", "requires_subtype": false}
    ]
  },
  "id": 9
}
```

---

## IoT Bridge API (cimprod.iot)

**Endpoint:** `POST /api/iot/events`  
**Authentication:** HMAC-SHA256 signature in `X-Cimprod-Signature` header  
**Content-Type:** `application/json`

### POST /api/iot/events

Ingest an equipment event from a sensor/PLC.

**Request:**
```bash
curl -X POST http://localhost:8069/api/iot/events \
  -H "Content-Type: application/json" \
  -H "X-Cimprod-Signature: sha256=<HMAC-SHA256 of body>" \
  -d '{
    "ts": "2024-01-15T15:00:00Z",
    "equipment": "BC1",
    "type": "stop",
    "reason": "IM",
    "metrics": {
      "vibration": 12.3,
      "temperature": 78.1
    }
  }'
```

**HMAC Signature Computation:**
```python
import hmac
import hashlib

body = b'{"ts":"2024-01-15T15:00:00Z",...}'
secret = os.getenv('CIMPROD_IOT_SECRET')
sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
header = f"sha256={sig}"
```

**Response (201):**
```json
{
  "event_id": 128,
  "equipment": "BC1",
  "event_type": "stop",
  "register_id": 42,
  "status": "created"
}
```

**Error (400):**
```json
{
  "error": "Invalid signature",
  "status": "rejected"
}
```

---

## Dashboard API (cimprod.dashboard)

**Endpoint:** `GET /api/dashboard/stream`  
**Authentication:** Odoo session cookie  
**Content-Type:** `text/event-stream`

### GET /api/dashboard/stream

Server-Sent Events (SSE) stream of real-time KPI updates.

**Request:**
```bash
curl http://localhost:8069/api/dashboard/stream \
  -H "Accept: text/event-stream"
```

**Response (streaming):**
```
event: kpi_update
data: {"oee": 0.912, "production_24h": 2150, "active_stops": 1, "anomaly_risks": 1}

event: event_created
data: {"id": 128, "equipment": "BC1", "type": "stop", "duration_minutes": 45}

event: anomaly_alert
data: {"equipment": "BC1", "score": 0.78, "risk": "high"}
```

**Query Parameters:**
- `date_start`: Filter events (ISO date)
- `date_end`: Filter events (ISO date)
- `line_id`: Filter by production line (optional)

---

## Error Handling

All JSON-RPC responses follow standard error format:

```json
{
  "jsonrpc": "2.0",
  "error": {
    "code": -1,
    "message": "Business rule violation",
    "data": {
      "rule": "VR-003",
      "details": "Event overlaps with existing stop on BC1 from 03:45 to 04:30"
    }
  },
  "id": 10
}
```

**Common Error Codes:**
- `-1`: Business rule violation (VR-001..VR-010)
- `-2`: Authentication failed (JWT expired or invalid)
- `-3`: Authorization denied (insufficient permissions)
- `-4`: Not found (register, equipment, etc.)
- `-5`: Conflict (overlapping events, invalid state transition)

---

## Rate Limiting

- PWA: 100 requests/min per user
- IoT Bridge: 1000 requests/min (global)
- Dashboard (SSE): No rate limit (streaming)


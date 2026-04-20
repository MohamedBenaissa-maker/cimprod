# CIMPROD System Architecture

## C1: System Context Diagram

```mermaid
graph TB
    User["👤 Plant Personnel<br/>(Operators, Leaders, Managers)"]
    PWA["📱 PWA<br/>(Vue 3 + Vite)"]
    Backend["🏭 CIMPROD<br/>Backend<br/>(Odoo 11)"]
    PLC["⚙️ PLC<br/>(Sensors, State)"]
    MQTT["📡 MQTT Broker<br/>(Mosquitto)"]
    OPC["🔌 OPC-UA<br/>(Equipment)"]
    DB["🗄️ PostgreSQL<br/>(Audit Trail)"]
    Email["📧 Email<br/>(Notifications)"]

    User -->|"Shift register<br/>Production events"| PWA
    PWA -->|"JWT auth<br/>JSON-RPC"| Backend
    Backend -->|"Read/Write<br/>Equipment status"| Backend
    Backend -->|"Send notifications"| Email
    PLC -->|"IoT events<br/>MQTT"| MQTT
    PLC -->|"State queries"| OPC
    MQTT -->|"Forward events<br/>HMAC signed"| Backend
    OPC -->|"Poll equipment"| Backend
    Backend -->|"Persist<br/>Chatter audit"| DB

    style User fill:#e1f5ff
    style PWA fill:#fff3e0
    style Backend fill:#f3e5f5
    style MQTT fill:#e8f5e9
    style DB fill:#fce4ec
```

## C2: Container Diagram

```mermaid
graph TB
    subgraph Web["Web/Mobile Layer"]
        PWA["PWA<br/>(Static: /pwa/)"]
        Dashboard["OWL Dashboard<br/>(/web#action=...)"]
    end

    subgraph Odoo["CIMPROD Backend<br/>(Odoo 11)"]
        ORM["ORM Layer<br/>(Models, Rules)"]
        Controllers["Controllers<br/>(/api/iot, /api/pwa, /api/dashboard)"]
        Services["Services<br/>(kpi_engine, anomaly_engine, rotation_engine)"]
        Reports["Reports<br/>(QWeb PDF)"]
    end

    subgraph Data["Data Layer"]
        DB[("PostgreSQL<br/>(Audit Trail, Chatter)")]
        FileStore["File Store<br/>(PDF Attachments)"]
    end

    subgraph IoT["IoT Bridge<br/>(Microservice)"]
        MQTT_Sub["MQTT Subscriber<br/>(cement/+/+/events)"]
        OPC_Client["OPC-UA Client<br/>(Future)"]
        Signer["HMAC Signer<br/>(req → Odoo)"]
    end

    subgraph External["External Systems"]
        PLC["Plant PLC<br/>(Sensors)"]
        MailServer["Mail Server<br/>(SMTP)"]
    end

    PWA -->|"HTTPS<br/>JWT"| Controllers
    Dashboard -->|"Chatter updates<br/>SSE"| Controllers
    Controllers -->|"ORM queries<br/>Record rules"| ORM
    Controllers -->|"Compute KPIs<br/>Scores"| Services
    Reports -->|"Render<br/>(wkhtmltopdf)"| FileStore
    ORM -->|"Read/write"| DB
    Reports -->|"Store"| FileStore

    MQTT_Sub -->|"Parse events"| Signer
    OPC_Client -->|"Poll state"| Signer
    Signer -->|"POST /api/iot/events<br/>(signed)"| Controllers

    PLC -->|"Emit MQTT"| MQTT_Sub
    PLC -->|"OPC-UA server"| OPC_Client
    Controllers -->|"Send via API"| MailServer

    style PWA fill:#fff3e0
    style Dashboard fill:#f3e5f5
    style ORM fill:#f3e5f5
    style Controllers fill:#f3e5f5
    style Services fill:#f3e5f5
    style Reports fill:#f3e5f5
    style DB fill:#fce4ec
    style FileStore fill:#fce4ec
    style MQTT_Sub fill:#e8f5e9
    style OPC_Client fill:#e8f5e9
    style Signer fill:#e8f5e9
```

## C3: Component Diagram (CIMPROD Backend)

```mermaid
graph LR
    subgraph Models["Models & Business Logic"]
        SR["shift_register<br/>(state machine)"]
        EVT["shift_event<br/>(event log)"]
        PROD["shift_production<br/>(metrics)"]
        STOCK["shift_stock<br/>(inventory)"]
        EQUIP["production_equipment<br/>(master data)"]
        USERS["res_users<br/>(shift groups)"]
    end

    subgraph Engines["Service Engines"]
        ROT["rotation_engine<br/>(9-day cycle)"]
        KPI["kpi_engine<br/>(OEE, MTBF, MTTR)"]
        ANOM["anomaly_engine<br/>(IsolationForest)"]
        EXPORT["data_export<br/>(CSV/JSON)"]
    end

    subgraph Controllers["API Controllers"]
        IOT["iot.py<br/>(POST /api/iot/events)"]
        PWA["pwa_api.py<br/>(JSON-RPC)"]
        DASH["dashboard.py<br/>(SSE stream)"]
        AUTH["pwa_auth.py<br/>(JWT issue)"]
    end

    subgraph Views["User Interfaces"]
        Forms["OWL Forms<br/>(shift_register, events)"]
        Lists["Tree/Kanban Lists<br/>(registers, equipment)"]
        Reports["QWeb Reports<br/>(daily PDF)"]
    end

    subgraph Rules["Security & Validation"]
        RULES["ir.rule<br/>(Row-level access)"]
        VALIDATE["@api.constrains<br/>(Business rules)"]
        WORKFLOW["State Machine<br/>(draft → locked)"]
    end

    SR -->|Read/Write| RULES
    EVT -->|Create→is_running| EQUIP
    PROD -->|Auto-compute| KPI
    STOCK -->|Delta check| VALIDATE
    USERS -->|Rotation|Rotation Engine

    IOT -->|Create event| EVT
    PWA -->|CRUD| PROD
    PWA -->|Query| SR
    DASH -->|Stream KPIs| KPI
    AUTH -->|Issue JWT| PWA

    Forms -->|Render| SR
    Lists -->|Display| EVT
    Reports -->|Generate PDF| SR

    SR -->|Validate| WORKFLOW
    EVT -->|Check overlap| VALIDATE
    EQUIP -->|Score| ANOM

    style Models fill:#f3e5f5
    style Engines fill:#fff3e0
    style Controllers fill:#e3f2fd
    style Views fill:#e8f5e9
    style Rules fill:#fce4ec
```

## Key Architectural Decisions

### 1. Microservice IoT Bridge (Not Embedded)
**Why:** Separates real-time ingestion from Odoo's transaction cycle. Allows independent scaling and restart.

### 2. MQTT over OPC-UA (Primary)
**Why:** MQTT is stateless, firewall-friendly, and decouples sensors from Odoo's availability.

### 3. Row-Level Security (ir.rule)
**Why:** Operators see only their shift/line. Auditable at ORM level, not just UI.

### 4. Computed Fields + store=True (Selective)
**Why:** Balances real-time accuracy (KPIs always fresh) with query speed (snapshots cached).

### 5. IsolationForest (Not ARIMA)
**Why:** No stationarity assumption. Equipment degrades nonlinearly. Explainable features.

### 6. Custom OWL Dashboard (Not Default Odoo)
**Why:** Modern dark UI, glassmorphism, ceramic-industry branding. Odoo default is purple SaaS.

## Data Flow: Operator Records a Stop Event

```mermaid
sequenceDiagram
    participant Op as Operator<br/>(PWA)
    participant PWA_API as /api/pwa<br/>(JWT + JSON-RPC)
    participant Odoo as CIMPROD<br/>(Backend)
    participant DB as PostgreSQL<br/>(Audit Trail)
    participant Mail as Email<br/>(Chef de Poste)

    Op->>PWA_API: event.create({equipment, type, start, reason})
    PWA_API->>Odoo: POST /api/pwa/event.create (signed JWT)
    Odoo->>Odoo: Validate (overlap, reason-type match)
    Odoo->>Odoo: Auto-set is_running=False
    Odoo->>DB: INSERT cimprod.shift.event + chatter
    DB-->>Odoo: ✓ Created (timestamp, user, IP logged)
    Odoo->>Mail: Send notification (chef de poste)
    Mail-->>Mail: Chef notified
    Odoo-->>PWA_API: {id, equipment, duration_minutes}
    PWA_API-->>Op: UI: Event recorded ✓
    Op->>PWA_API: dashboard.refresh()
    PWA_API->>Odoo: GET /api/dashboard/stream (SSE)
    Odoo-->>PWA_API: {kpis, downtime_pareto, live_events}
    PWA_API-->>Op: UI: KPIs updated in real-time
```

## Data Flow: PDF Report Generation (Cron)

```mermaid
sequenceDiagram
    participant Cron as Odoo Cron<br/>(nightly 22:15)
    participant Register as shift_register<br/>(state machine)
    participant Report as QWeb<br/>(wkhtmltopdf)
    participant Attach as ir.attachment<br/>(PDF store)
    participant Mail as Odoo Bus<br/>(mail.activity)

    Cron->>Register: Find registers with state='approved'
    Register-->>Cron: Today's 3 shifts × 2 lines = 6 regs
    Cron->>Cron: Aggregate KPIs across shifts
    Cron->>Report: render_qweb_pdf(daily_report_template)
    Report->>Report: Fetch events, production, stock for [00:00, 23:59]
    Report->>Report: Compute Pareto (stop_reason_id.code)
    Report->>Report: Render Mermaid chart → PNG (via pyppeteer)
    Report-->>Attach: PDF byte string (100+ kB)
    Attach->>Attach: Create ir.attachment (link to registers + chef de département)
    Attach->>Mail: Create mail.activity (auto-assign to dept_manager)
    Mail-->>Mail: Dept manager notified (Email + Odoo chatter)
    Cron-->>Cron: ✓ Daily report locked
```

## Data Flow: Anomaly Detection Nightly Cron

```mermaid
sequenceDiagram
    participant Cron as Cron<br/>(23:45)
    participant Equip as cimprod.production.equipment
    participant KPI as kpi_engine.compute
    participant Anom as anomaly_engine.score
    participant Model as ir.attachment<br/>(pickled model)
    participant Score as anomaly_score
    participant Alert as mail.activity<br/>(Chef de Service)

    Cron->>Equip: For each equipment_id
    Equip->>KPI: Compute features: (stops, MTBF, prod_rate, ...) over last 7d
    KPI-->>Cron: Feature vector [10 features]
    Cron->>Model: Fetch pickled IsolationForest + scaler
    Model-->>Cron: Model loaded (v42, trained on 180d history)
    Cron->>Anom: score(feature_vector) → anomaly_score ∈ [0, 1]
    Anom-->>Cron: score=0.82 (high risk)
    Cron->>Score: Create anomaly_score record
    Score->>Score: risk = 'high' (score > 0.7)
    Score->>Alert: Create mail.activity (Chef de Service)
    Alert-->>Alert: "Equipment BC1 at risk of failure in 24–48h"
    Cron-->>Cron: ✓ Scoring complete
```

## Security Model

### Record Rules (ir.rule)
- **Operator:** Sees only own group's current-day registers
- **Chef de Poste:** Sees own group + all shifts of own line (current day only)
- **Chef de Service:** Sees own line (all time)
- **Chef de Département:** Read-only across all (analytics only)

### API Authentication
- **PWA:** JWT (15 min expiry, refresh on 7d)
- **IoT Bridge:** HMAC-SHA256 on request body

### Audit Trail (ALCOA+)
- Every state transition logged to mail.thread
- User, IP, user-agent, timestamp immutable (PostgreSQL history)
- Chatter shows all changes (no direct SQL updates)


# CIMPROD 15-Minute Jury Demo Script

## Setup (Pre-demo Checklist)

- [ ] Docker services running: `docker-compose up -d` (wait ~90 sec for health checks)
- [ ] Verify Odoo at http://localhost:8069 (login: admin / admin)
- [ ] Verify MQTT broker at port 1883 (mosquitto running)
- [ ] Verify PWA at http://localhost:8069/pwa (redirects or static bundle)
- [ ] Seeded demo data loaded (Run the post_init_hook if not already done)
- [ ] System clock synced (timestamps matter for overlap checks)

## Scenario

**Day:** 2024-01-15 (Monday)  
**Line:** Ligne 1 (two-line cement plant)  
**Shift:** Nuit (22:00–06:00, previous shift Après-midi)  
**Group:** Groupe A (Chef de Poste = Chef Nuit, Opérateurs 1-3)

---

## 1. Operator Records a Stop Event (PWA) — 3 min

**Actor:** Operator (tablet, PWA)

1. Navigate to PWA: http://localhost:8069/pwa
   - Login: operator1 / pin:0000
   - Home screen shows: "Aujourd'hui, Ligne 1, Nuit"

2. Tap **"Nouvel événement"** → Event creation form
   - Equipment: BC1 (raw mill crusher)
   - Type: **Arrêt** (Stop)
   - Reason: **IM** (Incident Mécanique)
   - Start time: 2024-01-15 03:45
   - Duration: 45 minutes → Auto-fill end time 04:30
   - Incident subtype: **Mécanique**
   - Description: "Vibration anomaly detected; bearing temperature 78°C"

3. Tap **"Enregistrer"** → Event saved
   - UI confirms: ✓ "Événement enregistré" (green toast)
   - PWA queues event in IndexedDB (demo online, so syncs immediately)

**Backend Effect:**
- cimprod.shift.event created (source='manual')
- bc1.is_running = False (auto-update)
- OEE recomputed: availability drops to 0.906 (7.25h run / 8h shift)
- Chatter notification sent to Chef de Poste

---

## 2. Chef de Poste Validates Shift Register (Backend) — 4 min

**Actor:** Chef de Poste (desktop, Odoo backend)

1. Navigate to: **CIMPROD → Shift Registers** (list view)
   - Filter: Date = 2024-01-15, Line = Ligne 1, Shift = Nuit
   - Click register: REG/20240115/L1/N
   - Status badge: **"En cours"** (in_progress, yellow)

2. **Form Layout** (left = metadata, center = timeline, right = validation):
   - **Left column:**
     - Line: Ligne 1
     - Shift: Nuit (22:00–06:00)
     - Date: 2024-01-15
     - Group: Groupe A ✓
     - Chef: Chef Nuit ✓
     - Operators: Op1, Op2, Op3

   - **Center: Event Timeline** (horizontal 8h axis)
     - BC1 stop: 03:45–04:30 (red block, labeled "IM — Vibration")
     - Click to edit/view full details

   - **Right: Validation Stepper**
     - Draft ✓
     - **En cours** ← current
     - À valider
     - Validé
     - Approuvé
     - Clôturé

3. Scroll down to **Production summary:**
   - Equipment: BC1
   - Quantity produced: 350 t
   - Running hours: 7.25 h
   - Stop hours: 0.75 h
   - OEE: 90.6% (A=0.906, P=1.0, Q=1.0)
   - ⚠️ Warning badge: "1.0 h stops > 45 min industry average"

4. Click **"Valider et fermer"** button (blue, top-right)
   - Triggers validation:
     - ✓ No empty quantities
     - ✓ Events have valid times
     - ✓ No overlaps
     - ✓ All stop reasons properly coded
   - State: **in_progress → pending**
   - Chatter logs: "[14:00] Chef Nuit soumis pour approbation" + IP, user-agent

---

## 3. System Generates PDF Report (Cron Simulation) — 2 min

**Actor:** System (simulated cron, runs at 22:15)

1. **Manual trigger** (for demo): Open register form, click **"Générer rapport PDF"** button
   - Backend renders QWeb template: `daily_report_template.xml`
   - Fetches: all 3 shifts, all events, production, stock, kpis
   - Renders: Mermaid → PNG (via pyppeteer)
   - Outputs: 112 kB PDF (A4 landscape)

2. **PDF sections visible:**
   - Header: Plant logo + "2024-01-15 Ligne 1" + accent bar
   - Cover: 3-shift summary, OEE 91.2%, total production 1050 t
   - Production table: Equipment × Product × Qty
   - Events timeline: All 24h events (colored by type)
   - Downtime Pareto: "IM" dominates (45 min of 180 min total downtime)
   - Incident detail: Full description of BC1 vibration issue
   - KPI footer: Availability 90.6%, Performance 98.5%, Quality 100%, MTBF 127h, MTTR 1.2h
   - Signatures block: 3 Chef boxes (handwritten/digital signature placeholders)

3. PDF attached to register: **ir.attachment** (linked to pdf_attachment_id)
   - Downloadable from UI
   - Emailed to Chef de Département

---

## 4. Real-time Dashboard Shows KPIs (OWL) — 2 min

**Actor:** Plant Manager (desktop, dashboard)

1. Navigate to: **CIMPROD → Dashboard** (client action)
   - Dark theme, glassmorphism cards, cement-industry orange accents

2. **Hero Strip** (4 cards, auto-update via SSE /api/dashboard/stream):
   - **Live OEE:** 91.2% ↑ (last 24h, Ligne 1 + Ligne 2 combined)
   - **24h Production:** 2,150 t (cumulative)
   - **Active Stops:** 1 (BC1, IM — started 03:45, ongoing)
   - **Anomaly Risks:** 1 (BC1 flagged high risk, bearing temp trend ↑)

3. **Line Heatmap** (24h Equipment × Hour grid):
   - BC1: green (00:00–03:44), red (03:45–04:30), green (04:31–23:59)
   - VRM1: green (all day)
   - FOUR_L1: orange (slow, 60% nominal rate)
   - Click red cell → drill into event details

4. **Downtime Pareto** (7-day rolling):
   - Bar chart: IM (180 min), ArrP (120 min), SP (45 min)
   - Cumulative line: reaches 100% at IM
   - Toggle: "Ligne 1 only" shows BC1 dominates

5. **Live Event Feed** (bottom):
   - 2024-01-15 03:45 | BC1 | IM | Vibration anomaly (red badge)
   - 2024-01-15 04:30 | BC1 | Start | Running (green badge)
   - ... (scroll to see 50 most recent)

---

## 5. IoT Bridge Auto-Creates Event (MQTT Simulation) — 2 min

**Actor:** System (MQTT sensor simulation)

1. **Pre-published MQTT message** (via mosquitto_pub from bridge container):
   ```json
   {
     "ts": "2024-01-15T15:00:00Z",
     "equipment": "FOUR_L1",
     "type": "stop",
     "reason": "EU",
     "metrics": {
       "vibration": 8.2,
       "temperature": 85.5
     }
   }
   ```

2. **IoT Bridge receives:**
   - Parses JSON
   - Computes HMAC-SHA256 signature
   - POSTs to Odoo /api/iot/events (signed)

3. **Odoo /api/iot/events controller:**
   - Verifies HMAC (checks shared secret)
   - Creates cimprod.shift.event (source='iot')
   - Links to today's active register (Ligne 1, Après-midi shift)
   - Auto-sets is_running=False

4. **Observable:**
   - Backend shows new event in timeline (iot source badge)
   - Dashboard updates in real-time (SSE stream)
   - Event appears in live feed within <2 sec

---

## 6. Predictive Maintenance Alert (Anomaly Scoring) — 1 min

**Actor:** System (nightly anomaly cron, manually triggered for demo)

1. **Trigger:** Click button "Run Anomaly Scoring" (for demo, normally runs at 23:45)
   - Backend: anomaly_engine.score_equipment(bc1)
   - Loads pickled IsolationForest model (trained on 180 days history)
   - Extracts features: (num_unplanned_stops, cumulative_downtime_h, mtbf_trend, ...)
   - Scores today: anomaly_score = 0.78 → risk='high' (red)

2. **Effect:**
   - cimprod.anomaly_score record created
   - **mail.activity** auto-created, assigned to Chef de Service
   - Email notification sent: "⚠️ BC1 at high risk (score 0.78). Expected failure window: 24–48h. Recommend preventive bearing replacement."

3. **Dashboard updates:**
   - "Anomaly Risks: 1" card shows red badge
   - Click to reveal: "BC1 high (78%) — bearing temp rising (trend ↑)"

---

## 7. Shift Handover & Next Shift Pre-Creation

1. **Before shift transition (22:00):**
   - Nightly cron (23:30): Creates registers for next day
   - Pre-fills: group_id (from rotation), chef_poste_id, operator_ids
   - State: draft
   - Operators log in next morning, find register ready

2. **Continuity check:**
   - Next shift's register checks: "Is BC1 running from previous shift?"
   - If yes, validates that an 'in_service' event exists at shift boundary
   - If missing, warns: "BC1 handed over, but no in_service event logged"

---

## Q&A for Jury

### Q: "How do you guarantee ALCOA+ compliance?"

**A:** Mail.thread logs every state transition (submit, approve, reject) with:
- User ID + email
- Timestamp (PostgreSQL server time)
- IP address
- User-agent (browser / PWA)
- Chatter message (human-readable reason)
- **No direct SQL updates** — all changes via ORM, traceable

PostgreSQL audit extension (optional) provides full row versioning if needed.

### Q: "What if MQTT fails? Is production data lost?"

**A:** 
1. Bridge queues events locally (asyncio buffer)
2. Retry logic (exponential backoff) for failed POSTs
3. If Odoo is down, operator can still record events in PWA (offline queue in IndexedDB)
4. On reconnect, PWA auto-syncs (Workbox service worker)
5. Worst case: operator manually re-enters lost time-window event

### Q: "How is the anomaly model trained?"

**A:**
- IsolationForest trained on **180 days** of kpi_snapshot + equipment history
- Contamination = 0.1 (expect 10% anomalies in training set)
- Features: (num_stops_7d, MTBF_trend, production_rate_variance, cumulative_hours, maintenance_overdue_days, ...)
- Retrains nightly (incremental)
- Model stored in ir.attachment (pickled + base64)

### Q: "Why not just use Odoo's built-in alerts?"

**A:**
- Odoo's mail.activity is UI-driven (requires manual clicks)
- Our system is **automated**: cron → scoring → auto-activity + email (no UI required)
- CIMPROD's anomaly_engine hooks into shift events (equipment state), not just business metrics

### Q: "Can the PWA work offline?"

**A:** Yes.
- Workbox service worker caches app shell + assets
- IndexedDB queues writes (event.create, production.upsert, stock.upsert)
- When back online, syncs automatically
- Operator sees: "Hors ligne — 3 éléments en attente" badge

---

## Timing Notes

- **Sections 1–3:** 9 minutes (core demo: event → validation → PDF)
- **Section 4:** 2 minutes (dashboard KPI refresh)
- **Section 5:** 2 minutes (MQTT ingestion, real-time update)
- **Section 6:** 1 minute (anomaly alert)
- **Section 7:** 1 minute (handover continuity check)
- **Total:** 15 minutes + Q&A buffer

---

## Fallback Plan (If Docker Fails)

1. Pre-recorded 2-minute demo video (MP4) showing:
   - PWA event creation
   - Backend validation
   - PDF generation
   - Dashboard KPI update
2. Live code walkthrough: Show key files (shift_register.py, kpi_engine.py, security.xml)
3. Explain architecture with diagrams (architecture.md Mermaid graphs)


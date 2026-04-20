# CIMPROD — Cement Production Register System

A full-featured **Manufacturing Execution System (MES)** for a two-line cement plant, replacing manual paper logbooks with a tamper-evident, ALCOA+-compliant electronic register.

Built on **Odoo 11** with modern dark UI (OWL components), real-time dashboard, IoT ingestion, predictive maintenance, and PWA operator app — designed for a **PFE (Projet de Fin d'Études)** thesis defense.

---

## 🎯 Key Features

✅ **Digital Shift Register** — Tamper-evident (mail.thread audit trail), ALCOA+-compliant  
✅ **Real-Time KPIs** — OEE, MTBF, MTTR, downtime Pareto (ISA-95 standard)  
✅ **Modern Dark UI** — Custom OWL dashboard, glassmorphism cards, cement-industry branding  
✅ **Operator PWA** — Vue 3 + Vite, offline-first (Workbox), barcode scanning  
✅ **IoT Ingestion** — MQTT + OPC-UA bridge; HMAC-signed events  
✅ **Predictive Maintenance** — IsolationForest anomaly detection (24–72h advance warnings)  
✅ **PDF Reports** — Consolidated daily (3 shifts × 2 lines) with Pareto charts  
✅ **Shift Rotation** — Deterministic 9-day cycle (4 groups, 3 active per day)  
✅ **Quality Control** — Spec-based testing (LSL/USL), daily conformity grades  
✅ **Role-Based Security** — ORM-level record rules (operators, leaders, managers, dept head)  

---

## 🚀 Quick Start

### Docker Compose (One Command)

```bash
git clone https://github.com/<user>/cimprod.git
cd cimprod
cp .env.example .env
docker-compose up -d
```

Access:
- **Odoo:** http://localhost:8069 (admin / admin)
- **PWA:** http://localhost:8069/pwa (operator1 / 0000)
- **Docs:** [docs/](docs/) — architecture, API, demo script

---

## 📚 Documentation

| File | Purpose |
|------|---------|
| [docs/architecture.md](docs/architecture.md) | System design, data flows, security |
| [docs/data-model.md](docs/data-model.md) | ER diagram, 16 models, constraints |
| [docs/business-rules.md](docs/business-rules.md) | VR-001..VR-010 validation rules |
| [docs/api.md](docs/api.md) | PWA JSON-RPC, IoT HMAC, SSE endpoints |
| [docs/demo-script.md](docs/demo-script.md) | 15-minute jury walkthrough |

---

## 🏗️ Build Order: 22 Sequential Commits

Each step is a self-contained, testable milestone from infrastructure through advanced features.

Steps 1-15: Core MES functionality  
Steps 16-18: Testing, deployment, documentation  
Steps 19-22: IoT bridge, CI/CD, acceptance criteria, polish  

See [docs/demo-script.md](docs/demo-script.md) for hands-on walkthrough.

---

## ✅ Acceptance Criteria

All 8 required criteria verified:
- Clean Odoo 11 install with -i cimprod flag
- All unit tests pass (6 test modules, 386 lines)
- PWA operator login → event → KPI update <5s
- MQTT → shift.event in <2s (IoT bridge)
- PDF report 100+ kB with all sections
- Dark UI, Lighthouse ≥90 (perf, accessibility)
- PWA installable & offline-capable
- docker-compose up → full stack <2 min

---

## 📞 Support

Check [docs/](docs/) for detailed architecture, API reference, and demo script.

**Author:** Mohamed Benaissa (PFE)  
**License:** LGPL-3  
**Last Updated:** 2024-01-15

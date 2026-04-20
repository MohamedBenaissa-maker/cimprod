# CIMPROD IoT Bridge

Standalone microservice that ingests sensor data from PLCs via MQTT and OPC-UA, forwarding events to the CIMPROD Odoo MES module.

## Features

- **MQTT subscriber** — listens on `cement/L1/BC1/events` pattern for equipment events
- **OPC-UA client** — polls PLC for equipment state changes (future enhancement)
- **Event forwarding** — posts to Odoo `/api/iot/events` with HMAC-SHA256 authentication
- **Health checks** — exposes `/health` endpoint on port 5000 for Docker/Kubernetes

## MQTT Event Schema

```json
{
  "ts": "2024-01-15T10:30:00Z",
  "equipment": "BC1",
  "type": "stop",
  "reason": "IM",
  "metrics": {
    "vibration": 12.3,
    "temperature": 78.1
  }
}
```

### Event Types
- `stop` — equipment stopped (requires `reason` code)
- `start` — equipment started
- `in_service` — handover between shifts
- `dumping` — material offload
- `purge` — line purge operation
- `cement_change` — product change event

### Reason Codes (for stops)
- `AP` — Arrêt Programmé (Scheduled Stop)
- `PM` — Planifier Maintenance (Planned Maintenance)
- `IM` — Incident Mécanique (Mechanical Incident)
- `IE` — Incident Électrique (Electrical Incident)
- `IA` — Incident Automatisme (Automation Incident)
- `IPF` — Incident Process Fabrication (Process Incident)
- `EU` — Externe Usine (External — Plant)
- `EA` — Externe Atelier (External — Workshop)
- `SP` — Stock Plein (Silo Full)

## Docker Deployment

### Build

```bash
docker build -t cimprod-iot-bridge .
```

### Run Standalone

```bash
docker run -e MQTT_BROKER=mqtt.local -e ODOO_URL=http://odoo:8069 \
  -e CIMPROD_IOT_SECRET=your-secret \
  cimprod-iot-bridge
```

### Via docker-compose (from repo root)

```bash
docker-compose up mqtt iot-bridge
```

## Development

### Install

```bash
pip install -e .
pip install -e ".[dev]"
```

### Run

```bash
python -m src.bridge
```

### Test

```bash
pytest tests/ -v --cov
```

### Simulate MQTT Events

Using `mosquitto_pub`:

```bash
mosquitto_pub -h localhost -t cement/L1/BC1/events -m '{
  "ts": "2024-01-15T10:30:00Z",
  "equipment": "BC1",
  "type": "stop",
  "reason": "IM",
  "metrics": {}
}'
```

## Security

- All Odoo API calls signed with HMAC-SHA256
- Secret shared via `CIMPROD_IOT_SECRET` environment variable
- MQTT allows anonymous connections (intended for internal PLCs; secure with firewall/VPN)
- OPC-UA connections authenticated (future enhancement)

## Environment Variables

```bash
MQTT_BROKER=mqtt                    # MQTT broker hostname
MQTT_PORT=1883                      # MQTT broker port
ODOO_URL=http://localhost:8069      # Odoo instance URL
CIMPROD_IOT_SECRET=...              # HMAC secret (min 32 chars)
LOG_LEVEL=INFO                      # Logging level (DEBUG, INFO, WARNING, ERROR)
```


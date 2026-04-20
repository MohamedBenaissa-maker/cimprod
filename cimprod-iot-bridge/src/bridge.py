"""CIMPROD IoT Bridge — MQTT + OPC-UA to Odoo event ingestion."""
import asyncio
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict

import aiohttp
import paho.mqtt.client as mqtt
from asyncua import Client
from asyncua.common import Node
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)


class CimprodIoTBridge:
    """MQTT/OPC-UA bridge ingesting sensor data into CIMPROD Odoo."""

    def __init__(self):
        self.mqtt_broker = os.getenv('MQTT_BROKER', 'mqtt')
        self.mqtt_port = int(os.getenv('MQTT_PORT', '1883'))
        self.odoo_url = os.getenv('ODOO_URL', 'http://localhost:8069')
        self.iot_secret = os.getenv('CIMPROD_IOT_SECRET', 'dev-secret')
        self.mqtt_client = None
        self.opc_client = None
        self.running = False
        self.event_queue: list[Dict[str, Any]] = []

    # ── MQTT ─────────────────────────────────────────────────────

    def _on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT connection callback."""
        if rc == 0:
            logger.info("MQTT connected successfully")
            client.subscribe("cement/+/+/events")
        else:
            logger.error(f"MQTT connection failed: {rc}")

    def _on_mqtt_message(self, client, userdata, msg):
        """MQTT message callback — parse and queue events."""
        try:
            payload = json.loads(msg.payload.decode('utf-8'))
            event = self._parse_mqtt_event(payload)
            if event:
                asyncio.create_task(self._post_event_to_odoo(event))
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in MQTT message: {e}")
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")

    def _parse_mqtt_event(self, payload: Dict[str, Any]) -> Dict[str, Any] | None:
        """
        Parse MQTT payload: {"ts":"ISO8601","equipment":"BC1","type":"stop|start",...}
        Returns a dict suitable for /api/iot/events POST.
        """
        try:
            return {
                'timestamp': payload.get('ts', datetime.utcnow().isoformat()),
                'equipment_code': payload.get('equipment'),
                'event_type': payload.get('type'),
                'reason_code': payload.get('reason'),
                'metrics': payload.get('metrics', {}),
                'source': 'iot',
            }
        except KeyError:
            logger.warning(f"Incomplete MQTT payload: {payload}")
            return None

    async def _post_event_to_odoo(self, event: Dict[str, Any]):
        """POST event to Odoo /api/iot/events with HMAC signature."""
        try:
            body = json.dumps(event).encode('utf-8')
            signature = self._compute_signature(body)

            async with aiohttp.ClientSession() as session:
                headers = {
                    'X-Cimprod-Signature': f"sha256={signature}",
                    'Content-Type': 'application/json',
                }
                async with session.post(
                    f"{self.odoo_url}/api/iot/events",
                    data=body,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status == 201:
                        logger.info(f"Event posted: {event['equipment_code']} {event['event_type']}")
                    else:
                        logger.warning(f"Odoo returned {resp.status}: {await resp.text()}")
        except asyncio.TimeoutError:
            logger.error("Timeout posting event to Odoo")
        except Exception as e:
            logger.error(f"Error posting event to Odoo: {e}")

    def _compute_signature(self, body: bytes) -> str:
        """Compute HMAC-SHA256 signature for request."""
        return hmac.new(
            self.iot_secret.encode('utf-8'),
            body,
            hashlib.sha256,
        ).hexdigest()

    def start_mqtt(self):
        """Start MQTT subscriber."""
        self.mqtt_client = mqtt.Client()
        self.mqtt_client.on_connect = self._on_mqtt_connect
        self.mqtt_client.on_message = self._on_mqtt_message

        try:
            self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, keepalive=60)
            self.mqtt_client.loop_start()
            logger.info(f"MQTT subscriber started on {self.mqtt_broker}:{self.mqtt_port}")
        except Exception as e:
            logger.error(f"Failed to connect to MQTT: {e}")

    # ── OPC-UA ───────────────────────────────────────────────────

    async def _monitor_opc_ua(self):
        """Monitor OPC-UA nodes for equipment state changes (future enhancement)."""
        # Placeholder for OPC-UA monitoring
        # In production, connect to PLC via OPC-UA and poll equipment status
        logger.info("OPC-UA monitoring not yet implemented")

    # ── Health check ─────────────────────────────────────────────

    async def health_check_server(self):
        """Run HTTP server for Kubernetes/Docker health checks."""
        from aiohttp import web

        async def health(request):
            return web.json_response({'status': 'healthy'})

        app = web.Application()
        app.router.add_get('/health', health)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, '0.0.0.0', 5000)
        await site.start()
        logger.info("Health check server started on port 5000")

    # ── Main ─────────────────────────────────────────────────────

    async def run(self):
        """Start all bridge services."""
        self.running = True
        logger.info("CIMPROD IoT Bridge starting...")

        self.start_mqtt()
        await asyncio.gather(
            self.health_check_server(),
            self._monitor_opc_ua(),
        )


def main():
    """Entry point."""
    bridge = CimprodIoTBridge()
    try:
        asyncio.run(bridge.run())
    except KeyboardInterrupt:
        logger.info("Bridge shutdown requested")


if __name__ == '__main__':
    main()


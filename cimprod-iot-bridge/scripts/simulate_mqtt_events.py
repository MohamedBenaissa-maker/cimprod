#!/usr/bin/env python3
"""Simulate MQTT events for CIMPROD IoT bridge testing and demo."""
import json
import time
from datetime import datetime

import paho.mqtt.client as mqtt


def publish_stop_event(client, equipment_code: str, reason: str, description: str = ""):
    """Publish a stop event to MQTT."""
    payload = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "equipment": equipment_code,
        "type": "stop",
        "reason": reason,
        "metrics": {
            "vibration": 12.3,
            "temperature": 78.1,
        },
    }
    if description:
        payload["description"] = description

    topic = f"cement/L1/{equipment_code}/events"
    client.publish(topic, json.dumps(payload))
    print(f"Published: {equipment_code} stop ({reason})")


def publish_start_event(client, equipment_code: str):
    """Publish a start event to MQTT."""
    payload = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "equipment": equipment_code,
        "type": "start",
    }
    topic = f"cement/L1/{equipment_code}/events"
    client.publish(topic, json.dumps(payload))
    print(f"Published: {equipment_code} start")


def demo_scenario(mqtt_broker: str = "localhost", mqtt_port: int = 1883):
    """Run a demo scenario: stop → restart sequence."""
    client = mqtt.Client()

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("✓ Connected to MQTT broker")
        else:
            print(f"✗ Connection failed: {rc}")

    client.on_connect = on_connect

    try:
        client.connect(mqtt_broker, mqtt_port, keepalive=60)
        client.loop_start()

        print("\n=== CIMPROD IoT Bridge Demo: MQTT Event Simulation ===\n")

        # Scenario: BC1 (Crusher) stops due to mechanical incident
        print("1. BC1 stops due to mechanical incident...")
        publish_stop_event(client, "BC1", "IM", "Vibration anomaly detected")
        time.sleep(2)

        # After 45 minutes
        print("\n2. (Simulating 45-minute stop)...")
        time.sleep(2)

        # BC1 restarts
        print("\n3. BC1 restarts...")
        publish_start_event(client, "BC1")
        time.sleep(2)

        # VRM1 (another equipment) scheduled stop
        print("\n4. VRM1 scheduled stop (planned maintenance)...")
        publish_stop_event(client, "VRM1", "PM", "Preventive bearing check")
        time.sleep(2)

        print("\n✓ Demo complete. Check Odoo dashboard for updates.")

    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    import sys

    broker = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 1883

    demo_scenario(broker, port)


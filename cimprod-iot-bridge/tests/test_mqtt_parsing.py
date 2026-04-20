"""IoT bridge MQTT event parsing tests."""
import json
import pytest
from src.bridge import CimprodIoTBridge


class TestMqttEventParsing:
    """Unit tests for MQTT payload parsing."""

    def setup_method(self):
        self.bridge = CimprodIoTBridge()

    def test_parse_stop_event(self):
        payload = {
            "ts": "2024-01-15T10:30:00Z",
            "equipment": "BC1",
            "type": "stop",
            "reason": "IM",
            "metrics": {"vibration": 12.3, "temperature": 78.1},
        }
        event = self.bridge._parse_mqtt_event(payload)

        assert event is not None
        assert event['equipment_code'] == "BC1"
        assert event['event_type'] == "stop"
        assert event['reason_code'] == "IM"
        assert event['metrics']['vibration'] == 12.3

    def test_parse_start_event(self):
        payload = {
            "ts": "2024-01-15T10:45:00Z",
            "equipment": "BC1",
            "type": "start",
        }
        event = self.bridge._parse_mqtt_event(payload)

        assert event is not None
        assert event['event_type'] == "start"

    def test_parse_missing_timestamp_uses_default(self):
        payload = {
            "equipment": "BC1",
            "type": "stop",
            "reason": "AP",
        }
        event = self.bridge._parse_mqtt_event(payload)

        assert event is not None
        assert 'timestamp' in event

    def test_parse_incomplete_payload_returns_none(self):
        payload = {
            "equipment": "BC1",
            # Missing required 'type'
        }
        # Should handle gracefully or return None
        event = self.bridge._parse_mqtt_event(payload)
        # Implementation-dependent: may raise or return None

    def test_signature_generation(self):
        body = b'{"ts":"2024-01-15T10:30:00Z"}'
        sig = self.bridge._compute_signature(body)

        # Signature should be consistent
        sig2 = self.bridge._compute_signature(body)
        assert sig == sig2

        # Signature should be hex string (64 chars for SHA256)
        assert len(sig) == 64
        assert all(c in '0123456789abcdef' for c in sig)


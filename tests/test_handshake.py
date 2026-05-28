"""
Tests for SCRUM-90: WebSocket handshake implementation.
Tests cover ws_client.WebSocketManager._on_open handshake behaviour
and utilities.DEFAULT_COMMANDS Handshake entry.
No tkinter / GUI imports are used.
"""
import json
import os
import re
import sys
import types
import unittest
from unittest.mock import MagicMock

# Ensure the project root is on sys.path so ws_client / utilities can be imported
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Stub out the `websocket` package before importing ws_client so that
# `websocket-client` does not need to be installed in the test environment.
_ws_stub = types.ModuleType("websocket")
_ws_stub.WebSocketApp = MagicMock()
sys.modules.setdefault("websocket", _ws_stub)

from ws_client import WebSocketManager  # noqa: E402
from utilities import DEFAULT_COMMANDS  # noqa: E402

# The static placeholder timestamp defined in DEFAULT_COMMANDS for Handshake
_STATIC_PLACEHOLDER = "2026-01-01T00:00:00Z"

# Regex that the live UTC timestamp must match
_UTC_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _handshake_payload():
    """Return the Handshake payload dict from DEFAULT_COMMANDS (fresh copy)."""
    entry = next(c for c in DEFAULT_COMMANDS if c["name"] == "Handshake")
    return dict(entry["payload"])


def _make_manager(handshake_payload=None):
    """Create a WebSocketManager with a MagicMock logger."""
    logger = MagicMock()
    manager = WebSocketManager(logger=logger, handshake_payload=handshake_payload)
    return manager, logger


class TestHandshakeSentOnOpen(unittest.TestCase):
    """test_handshake_sent_on_open – ws.send called once with valid JSON."""

    def test_handshake_sent_on_open(self):
        manager, logger = _make_manager(handshake_payload=_handshake_payload())
        mock_ws = MagicMock()

        manager._on_open(mock_ws)

        # send() must be called exactly once
        mock_ws.send.assert_called_once()

        # The single argument must be valid JSON containing action="handshake"
        sent_raw = mock_ws.send.call_args[0][0]
        sent_data = json.loads(sent_raw)
        self.assertEqual(
            sent_data.get("action"),
            "handshake",
            f"Expected action='handshake' in sent payload, got: {sent_data}",
        )

        # Logger must record a message starting with "Handshake sent:"
        logged_messages = [str(c.args[0]) for c in logger.log.call_args_list]
        self.assertTrue(
            any(m.startswith("Handshake sent:") for m in logged_messages),
            f"Expected a log entry starting with 'Handshake sent:'. Actual logs: {logged_messages}",
        )


class TestHandshakeTimestampIsLiveUTC(unittest.TestCase):
    """test_handshake_timestamp_is_live_utc – timestamp is replaced with real UTC time."""

    def test_handshake_timestamp_is_live_utc(self):
        manager, _ = _make_manager(handshake_payload=_handshake_payload())
        mock_ws = MagicMock()

        manager._on_open(mock_ws)

        sent_raw = mock_ws.send.call_args[0][0]
        sent_data = json.loads(sent_raw)
        ts = sent_data.get("timestamp", "")

        self.assertNotEqual(
            ts,
            _STATIC_PLACEHOLDER,
            "Timestamp must NOT be the static placeholder '2026-01-01T00:00:00Z'; "
            "it should be replaced with the live UTC time.",
        )
        self.assertRegex(
            ts,
            _UTC_TS_RE,
            f"Timestamp '{ts}' does not match expected pattern YYYY-MM-DDTHH:MM:SSZ",
        )


class TestNoHandshakeWhenPayloadIsNone(unittest.TestCase):
    """test_no_handshake_sent_when_payload_is_none – ws.send NOT called when handshake_payload=None."""

    def test_no_handshake_sent_when_payload_is_none(self):
        manager, logger = _make_manager(handshake_payload=None)
        mock_ws = MagicMock()

        manager._on_open(mock_ws)

        mock_ws.send.assert_not_called()

        # The only log message should be the standard "WebSocket connected." line
        logger.log.assert_called_once_with("WebSocket connected.")


class TestDefaultCommandsHandshakeEntry(unittest.TestCase):
    """Extra: verify DEFAULT_COMMANDS contains the expected Handshake entry (utilities.py)."""

    def test_handshake_entry_exists_in_default_commands(self):
        names = [c["name"] for c in DEFAULT_COMMANDS]
        self.assertIn("Handshake", names, f"DEFAULT_COMMANDS names: {names}")

    def test_handshake_entry_structure(self):
        entry = next(c for c in DEFAULT_COMMANDS if c["name"] == "Handshake")
        payload = entry["payload"]
        self.assertEqual(payload.get("action"), "handshake")
        self.assertEqual(payload.get("clientId"), "iot-simulator-client")
        self.assertEqual(payload.get("version"), "1.0.0")
        self.assertEqual(payload.get("timestamp"), _STATIC_PLACEHOLDER)


if __name__ == "__main__":
    unittest.main(verbosity=2)

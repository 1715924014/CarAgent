import json
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)
from fastapi.testclient import TestClient

from car_agent.api import create_app
from car_agent.session import SessionStore
from car_agent.session_repository import SQLiteSessionRepository


class FailingSaveRepository:
    def __init__(self, delegate):
        self.delegate = delegate

    def load(self, session_id):
        return self.delegate.load(session_id)

    def save(self, snapshot):
        raise OSError("disk unavailable")

    def delete_expired(self, cutoff):
        return self.delegate.delete_expired(cutoff)

    def count(self, cutoff):
        return self.delegate.count(cutoff)


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "sessions.db"
        self.repository = SQLiteSessionRepository(self.db_path)
        self.store = SessionStore(self.repository)
        self.client = TestClient(create_app(self.store))

    def tearDown(self):
        self.temp_dir.cleanup()

    def stream_events(self, payload, client=None):
        active_client = client or self.client
        with active_client.stream("POST", "/chat/stream", json=payload) as response:
            body = response.read().decode("utf-8")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])
        parsed = []
        for block in body.strip().split("\n\n"):
            lines = block.splitlines()
            event = next(
                line[6:].strip()
                for line in lines
                if line.startswith("event:")
            )
            data = json.loads(
                next(
                    line[5:].strip()
                    for line in lines
                    if line.startswith("data:")
                )
            )
            parsed.append((event, data))
        return parsed

    def test_chat_returns_message_and_session_state(self):
        response = self.client.post("/chat", json={"text": "\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6"})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("session_id", body)
        self.assertEqual(body["dialogue_state"], "idle")
        self.assertFalse(body["pending_confirmation"])
        self.assertEqual(body["planner_source"], "rules")
        self.assertIn("\u7a7a\u8c03\u5df2\u8c03\u5230 24 \u5ea6", body["message"])
        self.assertEqual(body["vehicle_state"]["hvac_temperature_c"], 24)

    def test_chat_session_supports_pending_confirmation(self):
        first = self.client.post(
            "/chat",
            json={
                "text": "\u6253\u5f00\u526f\u9a7e\u8f66\u7a97\u4e00\u70b9",
                "vehicle_state": {"speed_kph": 50},
            },
        )
        session_id = first.json()["session_id"]
        second = self.client.post(
            "/chat",
            json={"session_id": session_id, "text": "\u786e\u8ba4", "user_confirmed": True},
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["dialogue_state"], "awaiting_confirm")
        self.assertTrue(first.json()["pending_confirmation"])
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["dialogue_state"], "idle")
        self.assertEqual(second.json()["vehicle_state"]["passenger_window_percent"], 30)

    def test_chat_stream_returns_sse_events(self):
        events = self.stream_events(
            {"text": "\u5bfc\u822a\u5230\u6700\u8fd1\u7684\u5145\u7535\u7ad9"}
        )

        names = [name for name, _ in events]
        result = next(data for name, data in events if name == "result")

        self.assertEqual(
            names,
            [
                "session",
                "understanding",
                "planning",
                "safety",
                "tool",
                "final",
                "result",
            ],
        )
        self.assertEqual(
            result["vehicle_state"]["navigation_target"],
            "\u6700\u8fd1\u7684\u5145\u7535\u7ad9",
        )

    def test_chat_rejects_invalid_request(self):
        response = self.client.post("/chat", json={"text": ""})

        self.assertEqual(response.status_code, 422)

    def test_runtime_config_reports_model_settings_without_key_value(self):
        with patch.dict(
            "os.environ",
            {
                "CAR_AGENT_AGENT_MODE": "hybrid",
                "OPENAI_API_KEY": "secret-key",
                "OPENAI_BASE_URL": "https://api.deepseek.com",
                "OPENAI_MODEL": "deepseek-chat",
            },
            clear=True,
        ):
            response = self.client.get("/runtime/config")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["agent_mode"], "hybrid")
        self.assertTrue(body["api_key_configured"])
        self.assertEqual(body["base_url"], "https://api.deepseek.com")
        self.assertEqual(body["model"], "deepseek-chat")
        self.assertNotIn("secret-key", str(body))

    def test_chat_exposes_interaction_diagnostics(self):
        response = self.client.post("/chat", json={"text": "我想要去大理游玩，帮我规划一下路线"})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["need_category"], "trip_planning")
        self.assertEqual(body["response_strategy"], "suggest_then_offer_action")
        self.assertTrue(body["pending_suggestion"])
        self.assertEqual(body["vehicle_state"]["navigation_target"], "")

    def test_chat_response_includes_graph_events_for_dashboard_timeline(self):
        response = self.client.post("/chat", json={"text": "\u5bfc\u822a\u5230\u6700\u8fd1\u7684\u5145\u7535\u7ad9"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["events"],
            ["understanding", "planning", "safety", "tool", "final"],
        )

    def test_chat_diagnostics_report_direct_vehicle_control_need(self):
        response = self.client.post(
            "/chat",
            json={
                "text": "\u6253\u5f00\u526f\u9a7e\u8f66\u7a97\u4e00\u70b9",
                "vehicle_state": {"speed_kph": 50},
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["need_category"], "direct_control")

    def test_session_survives_app_reconstruction(self):
        first = self.client.post(
            "/chat",
            json={"text": "\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6"},
        ).json()
        second_client = TestClient(
            create_app(
                SessionStore(SQLiteSessionRepository(self.db_path))
            )
        )

        restored = second_client.post(
            "/chat",
            json={
                "session_id": first["session_id"],
                "text": "\u5f53\u524d\u8f66\u8f86\u72b6\u6001\u600e\u4e48\u6837",
            },
        ).json()

        self.assertEqual(restored["vehicle_state"]["hvac_temperature_c"], 24)

    def test_partial_vehicle_payload_does_not_reset_persisted_state(self):
        first = self.client.post(
            "/chat",
            json={"text": "\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6"},
        ).json()

        restored = self.client.post(
            "/chat",
            json={
                "session_id": first["session_id"],
                "text": "\u5f53\u524d\u8f66\u8f86\u72b6\u6001\u600e\u4e48\u6837",
                "vehicle_state": {"speed_kph": 50},
            },
        ).json()

        self.assertEqual(restored["vehicle_state"]["speed_kph"], 50)
        self.assertEqual(restored["vehicle_state"]["hvac_temperature_c"], 24)

    def test_stream_emits_error_when_persistence_fails(self):
        client = TestClient(
            create_app(
                SessionStore(FailingSaveRepository(self.repository))
            )
        )

        with self.assertLogs("car_agent.api", level="ERROR"):
            events = self.stream_events({"text": "hello"}, client=client)
        names = [name for name, _ in events]
        error = next(data for name, data in events if name == "error")

        self.assertEqual(error["code"], "session_persist_failed")
        self.assertNotIn("result", names)


if __name__ == "__main__":
    unittest.main()

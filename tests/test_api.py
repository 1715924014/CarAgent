import unittest
import warnings
from unittest.mock import patch

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)
from fastapi.testclient import TestClient

from car_agent.api import app


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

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
        with self.client.stream(
            "POST",
            "/chat/stream",
            json={"text": "\u5bfc\u822a\u5230\u6700\u8fd1\u7684\u5145\u7535\u7ad9"},
        ) as response:
            body = response.read().decode("utf-8")

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])
        self.assertIn("event: understanding", body)
        self.assertIn("event: planning", body)
        self.assertIn("event: tool", body)
        self.assertIn("event: final", body)
        self.assertIn("\u6700\u8fd1\u7684\u5145\u7535\u7ad9", body)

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


if __name__ == "__main__":
    unittest.main()

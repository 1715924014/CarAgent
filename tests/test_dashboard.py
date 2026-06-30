import unittest

from fastapi.testclient import TestClient

from car_agent.api import app


class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_dashboard_home_serves_html(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers["content-type"])
        self.assertIn("CarAgent", response.text)
        self.assertIn("/static/app.js", response.text)

    def test_dashboard_static_assets_are_served(self):
        css = self.client.get("/static/styles.css")
        js = self.client.get("/static/app.js")

        self.assertEqual(css.status_code, 200)
        self.assertIn("text/css", css.headers["content-type"])
        self.assertEqual(js.status_code, 200)
        self.assertIn("CarAgentDashboard", js.text)

    def test_dashboard_uses_single_chat_call_per_turn(self):
        js = self.client.get("/static/app.js")

        self.assertEqual(js.status_code, 200)
        self.assertNotIn('fetch("/chat/stream"', js.text)
        self.assertIn("response.events", js.text)


if __name__ == "__main__":
    unittest.main()

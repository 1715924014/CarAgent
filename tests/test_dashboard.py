import unittest
import warnings

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient` is deprecated.*",
)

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

    def test_dashboard_uses_stream_as_the_only_turn_request(self):
        js = self.client.get("/static/app.js")

        self.assertEqual(js.status_code, 200)
        self.assertIn('fetch("/chat/stream"', js.text)
        self.assertNotIn('fetch("/chat"', js.text)
        self.assertIn('event === "result"', js.text)
        self.assertIn('event === "error"', js.text)
        self.assertIn("TextDecoder", js.text)

    def test_dashboard_labels_response_snapshot_as_streamed(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertRegex(
            response.text,
            r'(?s)<section class="panel inspector-panel".*?'
            r'<span>来自 POST /chat/stream</span>.*?'
            r'<pre id="responseInspector">',
        )


if __name__ == "__main__":
    unittest.main()

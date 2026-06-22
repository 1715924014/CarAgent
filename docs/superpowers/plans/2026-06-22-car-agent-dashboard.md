# CarAgent Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a local FastAPI-hosted dashboard that visually explains and exercises the CarAgent LangGraph flow.

**Architecture:** FastAPI serves `index.html`, `styles.css`, and `app.js` from `src/car_agent/static`. The browser calls the existing `/chat` endpoint for stateful results and `/chat/stream` for event timeline playback.

**Tech Stack:** FastAPI, plain HTML/CSS/JavaScript, existing CarAgent REST and SSE endpoints, unittest/TestClient.

---

### Task 1: Static Route Tests

**Files:**
- Create: `tests/test_dashboard.py`
- Modify: none

- [ ] **Step 1: Write dashboard route tests**

```python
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
        self.assertIn("CarAgentDashboard", js.text)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_dashboard -v`

Expected: FAIL because `/` and static assets are not implemented yet.

### Task 2: FastAPI Static Mount

**Files:**
- Modify: `src/car_agent/api.py`
- Create: `src/car_agent/static/index.html`
- Create: `src/car_agent/static/styles.css`
- Create: `src/car_agent/static/app.js`
- Modify: `pyproject.toml`

- [ ] **Step 1: Mount static files and home route**

Add `StaticFiles`, `FileResponse`, and `Path` imports. Mount `/static` and return `index.html` from `/`.

- [ ] **Step 2: Create dashboard HTML shell**

Create semantic page regions for architecture, conversation, vehicle state, and event timeline. Include `styles.css` and `app.js`.

- [ ] **Step 3: Create dashboard styles**

Use a dense operational dashboard layout with restrained colors, fixed panel dimensions, responsive grids, and stable controls.

- [ ] **Step 4: Create dashboard JavaScript**

Implement a `CarAgentDashboard` object that:

- stores `sessionId`, `vehicleState`, and `pendingConfirmation`
- sends `/chat` POST requests
- sends `/chat/stream` POST requests and parses SSE chunks
- highlights graph nodes by event name
- renders vehicle state and timeline entries
- provides preset scenario buttons

- [ ] **Step 5: Package static assets**

Add `car_agent = ["static/*"]` under `[tool.setuptools.package-data]` in `pyproject.toml`.

### Task 3: Verification

**Files:**
- Test: `tests/test_dashboard.py`
- Existing tests: all tests

- [ ] **Step 1: Run dashboard tests**

Run: `python -m unittest tests.test_dashboard -v`

Expected: PASS.

- [ ] **Step 2: Run full test suite**

Run: `python -m unittest discover -s tests -v`

Expected: all tests pass.

- [ ] **Step 3: Run compile check**

Run: `python -m compileall -q src tests`

Expected: exit code 0.

- [ ] **Step 4: Run HTTP smoke**

Start: `python -m uvicorn car_agent.api:app --host 127.0.0.1 --port 8000`

Check:

- `GET /` returns dashboard HTML.
- `GET /static/app.js` returns JavaScript.
- `POST /chat` still changes vehicle state.

### Self-Review

- Spec coverage: The plan covers static dashboard, architecture visualization, conversation, vehicle state, event timeline, and packaging.
- Placeholder scan: No TBD/TODO placeholders remain.
- Type consistency: Route paths and filenames match the FastAPI implementation target.

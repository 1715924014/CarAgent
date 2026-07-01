import threading
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from car_agent.graph_runtime import CarAgentGraphRuntime
from car_agent.models import IntentType, RiskLevel, ToolPlan
from car_agent.session import SessionStore, build_session_store_from_env
from car_agent.session_repository import SQLiteSessionRepository


class MutableClock:
    def __init__(self, current):
        self.current = current

    def __call__(self):
        return self.current


class BlockingPlanner:
    def __init__(self):
        self.first_entered = threading.Event()
        self.second_entered = threading.Event()
        self.release = threading.Event()
        self._guard = threading.Lock()
        self.calls = 0
        self.active = 0
        self.max_active = 0

    def plan(self, user_text):
        with self._guard:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            if self.calls == 1:
                self.first_entered.set()
            if self.calls == 2:
                self.second_entered.set()
        if not self.release.wait(timeout=5):
            raise TimeoutError("planner release was not signaled")
        with self._guard:
            self.active -= 1
        return ToolPlan(
            intent=IntentType.CHAT,
            tool=None,
            args={"text": user_text},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )


class SessionStoreTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "sessions.db"
        self.repository = SQLiteSessionRepository(self.db_path)
        self.clock = MutableClock(datetime(2026, 6, 30, 8, 0, tzinfo=UTC))

    def tearDown(self):
        self.temp_dir.cleanup()

    def new_store(self, **kwargs):
        return SessionStore(self.repository, clock=self.clock, **kwargs)

    def test_new_store_restores_pending_confirmation(self):
        first = self.new_store()
        session_id = first.resolve_session_id(None)
        pending = first.run_turn(
            session_id,
            "打开副驾车窗一点",
            False,
            {"speed_kph": 50},
        )

        second = self.new_store()
        result = second.run_turn(session_id, "确认", True, {})

        self.assertTrue(pending.pending_confirmation)
        self.assertEqual(result.vehicle_state.passenger_window_percent, 30)
        self.assertFalse(result.pending_confirmation)

    def test_new_store_restores_pending_suggestion(self):
        first = self.new_store()
        session_id = first.resolve_session_id(None)
        first.run_turn(session_id, "我想要去大理游玩，帮我规划一下路线", False, {})

        second = self.new_store()
        result = second.run_turn(session_id, "开始导航", False, {})

        self.assertEqual(result.vehicle_state.navigation_target, "大理")

    def test_partial_vehicle_patch_preserves_existing_state(self):
        store = self.new_store()
        session_id = store.resolve_session_id(None)
        store.run_turn(session_id, "把空调调到 24 度", False, {})

        result = store.run_turn(
            session_id,
            "当前车辆状态怎么样",
            False,
            {"speed_kph": 50},
        )

        self.assertEqual(result.vehicle_state.speed_kph, 50)
        self.assertEqual(result.vehicle_state.hvac_temperature_c, 24)

    def test_idle_session_expires_after_ttl(self):
        store = self.new_store(ttl=timedelta(hours=24))
        session_id = store.resolve_session_id(None)
        store.run_turn(session_id, "把空调调到 24 度", False, {})
        self.clock.current += timedelta(hours=25)

        result = store.run_turn(session_id, "当前车辆状态怎么样", False, {})

        self.assertEqual(result.vehicle_state.hvac_temperature_c, 26)
        self.assertEqual(store.count(), 1)

    def test_same_session_turns_are_serialized(self):
        planner = BlockingPlanner()
        store = self.new_store(
            runtime_factory=lambda state: CarAgentGraphRuntime(
                vehicle_state=state,
                planner=planner,
            )
        )
        session_id = store.resolve_session_id(None)

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(store.run_turn, session_id, "first", False, {})
            self.assertTrue(planner.first_entered.wait(timeout=1))
            second_started = threading.Event()

            def run_second():
                second_started.set()
                return store.run_turn(session_id, "second", False, {})

            second = executor.submit(run_second)
            self.assertTrue(second_started.wait(timeout=1))
            self.assertFalse(planner.second_entered.wait(timeout=0.2))
            planner.release.set()
            first.result(timeout=2)
            second.result(timeout=2)

        self.assertEqual(planner.calls, 2)
        self.assertEqual(planner.max_active, 1)

    def test_different_sessions_can_run_concurrently(self):
        planner = BlockingPlanner()
        store = self.new_store(
            runtime_factory=lambda state: CarAgentGraphRuntime(
                vehicle_state=state,
                planner=planner,
            )
        )

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(store.run_turn, "session-a", "first", False, {})
            second = executor.submit(store.run_turn, "session-b", "second", False, {})
            self.assertTrue(planner.second_entered.wait(timeout=1))
            planner.release.set()
            first.result(timeout=2)
            second.result(timeout=2)

        self.assertEqual(planner.max_active, 2)

    def test_rejects_non_positive_ttl_configuration(self):
        with patch.dict(
            "os.environ",
            {"CAR_AGENT_SESSION_TTL_SECONDS": "0"},
            clear=True,
        ):
            with self.assertRaisesRegex(ValueError, "positive integer"):
                build_session_store_from_env()


if __name__ == "__main__":
    unittest.main()

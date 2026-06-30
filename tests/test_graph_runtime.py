import unittest
from datetime import UTC, datetime

from car_agent.graph_runtime import CarAgentGraphRuntime
from car_agent.models import DialogueState, IntentType, RiskLevel, ToolPlan, VehicleState


class FailingPlanner:
    def plan(self, user_text):
        raise RuntimeError("planner unavailable")


class FakePlanner:
    def __init__(self, plan):
        self._plan = plan

    def plan(self, user_text):
        return self._plan


class CarAgentGraphRuntimeTest(unittest.TestCase):
    def test_snapshot_restores_pending_confirmation_and_counter(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=50))
        runtime.invoke("\u6253\u5f00\u526f\u9a7e\u8f66\u7a97\u4e00\u70b9")
        snapshot = runtime.snapshot(
            "session-1",
            datetime(2026, 6, 30, tzinfo=UTC),
        )

        restored = CarAgentGraphRuntime.from_snapshot(snapshot)
        result = restored.invoke("\u786e\u8ba4", user_confirmed=True)

        self.assertEqual(restored.vehicle.state.passenger_window_percent, 30)
        self.assertFalse(result.pending_confirmation)
        self.assertEqual(snapshot.command_counter, 0)
        self.assertEqual(restored._counter, 1)

    def test_snapshot_copies_vehicle_state(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(hvac_temperature_c=24))

        snapshot = runtime.snapshot(
            "session-1",
            datetime(2026, 6, 30, tzinfo=UTC),
        )
        runtime.vehicle.state.hvac_temperature_c = 20

        self.assertEqual(snapshot.vehicle_state.hvac_temperature_c, 24)

    def test_stream_emits_progress_before_vehicle_mutation(self):
        runtime = CarAgentGraphRuntime()
        stream = runtime.stream("\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6")

        first_event, first_result = next(stream)

        self.assertEqual(first_event, "understanding")
        self.assertIsNone(first_result)
        self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 26)

        remaining = list(stream)
        self.assertEqual(
            [event for event, _ in remaining],
            ["planning", "safety", "tool", "final", "result"],
        )
        self.assertEqual(remaining[-1][1].vehicle_state.hvac_temperature_c, 24)

    def test_hvac_flow_uses_langgraph_runtime(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=0))

        result = runtime.invoke("\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6")

        self.assertEqual(result.dialogue_state, DialogueState.IDLE)
        self.assertIn("\u7a7a\u8c03\u5df2\u8c03\u5230 24 \u5ea6", result.message)
        self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 24)
        self.assertIn("understanding", result.events)
        self.assertIn("planning", result.events)
        self.assertIn("tool", result.events)
        self.assertIn("final", result.events)

    def test_planned_intent_refines_generic_need_diagnostics(self):
        cases = [
            ("\u6253\u5f00\u526f\u9a7e\u8f66\u7a97\u4e00\u70b9", "direct_control"),
            ("\u5f53\u524d\u8f66\u8f86\u72b6\u6001\u600e\u4e48\u6837", "vehicle_query"),
            ("\u4eca\u5929\u76ee\u7684\u5730\u5929\u6c14\u600e\u4e48\u6837", "information"),
        ]

        for text, expected_category in cases:
            with self.subTest(text=text):
                runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=50))
                result = runtime.invoke(text)

                self.assertEqual(result.need_category, expected_category)

    def test_driving_window_requires_and_accepts_confirmation(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=50))

        first = runtime.invoke("\u6253\u5f00\u526f\u9a7e\u8f66\u7a97\u4e00\u70b9")
        second = runtime.invoke("\u786e\u8ba4", user_confirmed=True)

        self.assertEqual(first.dialogue_state, DialogueState.AWAITING_CONFIRM)
        self.assertTrue(first.pending_confirmation)
        self.assertIn("\u9700\u8981\u4f60\u518d\u6b21\u786e\u8ba4", first.message)
        self.assertEqual(second.dialogue_state, DialogueState.IDLE)
        self.assertFalse(second.pending_confirmation)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 30)

    def test_new_command_clears_old_pending_confirmation(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=50))

        runtime.invoke("\u6253\u5f00\u526f\u9a7e\u8f66\u7a97\u4e00\u70b9")
        response = runtime.invoke("\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6")
        stale_confirm = runtime.invoke("\u786e\u8ba4", user_confirmed=True)

        self.assertIn("\u7a7a\u8c03\u5df2\u8c03\u5230 24 \u5ea6", response.message)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 0)
        self.assertIn("\u6211\u5728", stale_confirm.message)

    def test_online_degrades_when_network_unavailable(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(network_available=False))

        weather = runtime.invoke("\u4eca\u5929\u76ee\u7684\u5730\u5929\u6c14\u600e\u4e48\u6837")
        charging = runtime.invoke("\u9644\u8fd1\u5145\u7535\u7ad9\u5728\u54ea")

        self.assertEqual(weather.dialogue_state, DialogueState.DEGRADED)
        self.assertEqual(charging.dialogue_state, DialogueState.DEGRADED)
        self.assertIn("\u7f51\u7edc\u4e0d\u53ef\u7528", weather.message)
        self.assertIn("\u7f51\u7edc\u4e0d\u53ef\u7528", charging.message)

    def test_navigation_and_vehicle_state_query(self):
        runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=0))

        nav = runtime.invoke("\u5bfc\u822a\u5230\u6700\u8fd1\u7684\u5145\u7535\u7ad9")
        state = runtime.invoke("\u5f53\u524d\u8f66\u8f86\u72b6\u6001\u600e\u4e48\u6837")

        self.assertIn("\u6700\u8fd1\u7684\u5145\u7535\u7ad9", nav.message)
        self.assertEqual(runtime.vehicle.state.navigation_target, "\u6700\u8fd1\u7684\u5145\u7535\u7ad9")
        self.assertIn("\u5f53\u524d\u8f66\u901f", state.message)
        self.assertEqual(runtime.vehicle.state.navigation_target, "\u6700\u8fd1\u7684\u5145\u7535\u7ad9")

    def test_planner_failure_returns_safe_failed_response(self):
        runtime = CarAgentGraphRuntime(planner=FailingPlanner())

        result = runtime.invoke("\u6253\u5f00\u7a97\u6237")

        self.assertEqual(result.dialogue_state, DialogueState.FAILED)
        self.assertIn("\u53c2\u6570\u4e0d\u7b26\u5408", result.message)
        self.assertFalse(result.pending_confirmation)

    def test_trip_planning_answers_without_navigation_mutation(self):
        runtime = CarAgentGraphRuntime()

        result = runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(result.dialogue_state, DialogueState.IDLE)
        self.assertIn("大理", result.message)
        self.assertIn("导航", result.message)
        self.assertEqual(runtime.vehicle.state.navigation_target, "")
        self.assertEqual(result.need_category, "trip_planning")
        self.assertEqual(result.response_strategy, "suggest_then_offer_action")
        self.assertTrue(result.pending_suggestion)

    def test_trip_planning_follow_up_starts_navigation(self):
        runtime = CarAgentGraphRuntime()
        runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        result = runtime.invoke("开始导航")

        self.assertEqual(result.dialogue_state, DialogueState.IDLE)
        self.assertEqual(runtime.vehicle.state.navigation_target, "大理")
        self.assertEqual(result.response_strategy, "execute_tool")

    def test_unrelated_command_clears_pending_suggestion(self):
        runtime = CarAgentGraphRuntime()
        runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        result = runtime.invoke("把空调调到 24 度")

        self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 24)
        self.assertEqual(runtime.vehicle.state.navigation_target, "")
        self.assertFalse(result.pending_suggestion)

    def test_stuffy_comfort_request_suggests_without_opening_window(self):
        runtime = CarAgentGraphRuntime()

        result = runtime.invoke("车里有点闷")

        self.assertIn("通风", result.message)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 0)
        self.assertEqual(result.need_category, "comfort")
        self.assertEqual(result.response_strategy, "suggest_then_offer_action")

    def test_over_eager_llm_navigation_for_planning_text_is_downgraded(self):
        runtime = CarAgentGraphRuntime(
            planner=FakePlanner(
                ToolPlan(
                    intent=IntentType.VEHICLE_CONTROL,
                    tool="navigate_to",
                    args={"target": "大理"},
                    risk_level=RiskLevel.MEDIUM,
                    requires_local_gate=True,
                )
            )
        )

        result = runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(runtime.vehicle.state.navigation_target, "")
        self.assertEqual(result.need_category, "trip_planning")
        self.assertIn("大理", result.message)


if __name__ == "__main__":
    unittest.main()

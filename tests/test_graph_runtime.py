import unittest

from car_agent.graph_runtime import CarAgentGraphRuntime
from car_agent.models import DialogueState, VehicleState


class FailingPlanner:
    def plan(self, user_text):
        raise RuntimeError("planner unavailable")


class CarAgentGraphRuntimeTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()

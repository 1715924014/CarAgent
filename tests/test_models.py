import unittest

from car_agent.models import (
    GatewayDecision,
    GatewayDecisionType,
    IntentType,
    RiskLevel,
    ToolPlan,
    ToolResult,
    VehicleState,
)


class DomainModelTest(unittest.TestCase):
    def test_tool_plan_requires_tool_for_vehicle_control(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertTrue(plan.requires_local_gate)

    def test_gateway_decision_supports_confirm(self):
        decision = GatewayDecision(
            decision=GatewayDecisionType.CONFIRM,
            reason_code="DRIVING_CONFIRMATION_REQUIRED",
            message_for_user="当前车辆行驶中，打开车窗需要你再次确认。",
        )

        self.assertEqual(decision.decision, GatewayDecisionType.CONFIRM)

    def test_tool_result_records_state_delta(self):
        result = ToolResult(
            request_id="cmd_001",
            tool="set_hvac_temperature",
            status="success",
            message_for_user="空调已调到 24 度。",
            vehicle_state_delta={"hvac.front.temperature_c": 24},
        )

        self.assertEqual(result.vehicle_state_delta["hvac.front.temperature_c"], 24)

    def test_vehicle_state_defaults_are_safe_for_mvp(self):
        state = VehicleState()

        self.assertEqual(state.speed_kph, 0)
        self.assertEqual(state.gear, "P")
        self.assertTrue(state.driver_present)


if __name__ == "__main__":
    unittest.main()

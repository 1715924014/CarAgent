import unittest

from car_agent.models import GatewayDecisionType, IntentType, RiskLevel, ToolPlan, VehicleState
from car_agent.safety_gateway import SafetyGateway
from car_agent.tool_registry import ToolRegistry


class SafetyGatewayTest(unittest.TestCase):
    def setUp(self):
        self.gateway = SafetyGateway(ToolRegistry.default())

    def test_allows_safe_hvac_command(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState(speed_kph=0))

        self.assertEqual(decision.decision, GatewayDecisionType.ALLOW)

    def test_confirms_window_while_driving(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="open_window",
            args={"position": "passenger", "percentage": 30},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState(speed_kph=40))

        self.assertEqual(decision.decision, GatewayDecisionType.CONFIRM)
        self.assertEqual(decision.reason_code, "DRIVING_CONFIRMATION_REQUIRED")

    def test_rejects_invalid_parameter(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 5},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "ARG_OUT_OF_RANGE:temperature_c")

    def test_rejects_unknown_tool(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="start_engine",
            args={},
            risk_level=RiskLevel.BLOCKED,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "UNKNOWN_TOOL")


if __name__ == "__main__":
    unittest.main()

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

    def test_rejects_driver_absent_while_driving_before_confirmation(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="open_window",
            args={"position": "passenger", "percentage": 30},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState(speed_kph=40, driver_present=False))

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "DRIVER_NOT_PRESENT")

    def test_allows_window_while_driving_after_confirmation(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="open_window",
            args={"position": "passenger", "percentage": 30},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState(speed_kph=40), user_confirmed=True)

        self.assertEqual(decision.decision, GatewayDecisionType.ALLOW)
        self.assertEqual(decision.reason_code, "ALLOWED")

    def test_rejects_high_plan_risk(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.HIGH,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "RISK_LEVEL_BLOCKED")

    def test_rejects_blocked_plan_risk(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.BLOCKED,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "RISK_LEVEL_BLOCKED")

    def test_rejects_missing_tool(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool=None,
            args={},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "MISSING_TOOL")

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

    def test_rejects_unknown_parameter(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24, "unexpected": True},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "UNKNOWN_ARG:unexpected")
        self.assertIn("参数不符合车辆安全规则", decision.message_for_user)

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

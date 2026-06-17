import unittest
from dataclasses import FrozenInstanceError, asdict

from car_agent.models import (
    DialogueState,
    GatewayDecision,
    GatewayDecisionType,
    IntentType,
    RiskLevel,
    ToolPlan,
    ToolResult,
    VehicleState,
)


class DomainModelTest(unittest.TestCase):
    def test_tool_plan_records_field_values_and_supports_arg_reads(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(plan.args["temperature_c"], 24)
        self.assertTrue(plan.requires_local_gate)

    def test_frozen_models_reject_attribute_reassignment(self):
        plan = ToolPlan(intent=IntentType.CHAT, tool=None)
        result = ToolResult(
            request_id="cmd_001",
            tool="chat",
            status="success",
            message_for_user="ok",
        )

        with self.assertRaises(FrozenInstanceError):
            plan.tool = "set_hvac_temperature"
        with self.assertRaises(FrozenInstanceError):
            result.status = "failed"

    def test_tool_plan_args_cannot_be_mutated_after_construction(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"temperature_c": 24},
        )

        with self.assertRaises(TypeError):
            plan.args["temperature_c"] = 25

    def test_tool_plan_makes_defensive_copy_of_args(self):
        args = {"temperature_c": 24}
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args=args,
        )

        args["temperature_c"] = 25

        self.assertEqual(plan.args["temperature_c"], 24)

    def test_tool_plan_default_args_are_isolated(self):
        first = ToolPlan(intent=IntentType.CHAT, tool=None)
        second = ToolPlan(intent=IntentType.CHAT, tool=None)

        self.assertIsNot(first.args, second.args)

    def test_tool_plan_asdict_serializes_args_as_plain_dict(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"temperature_c": 24},
        )

        serialized = asdict(plan)

        self.assertEqual(serialized["args"], {"temperature_c": 24})
        self.assertIs(type(serialized["args"]), dict)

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

    def test_tool_result_state_delta_cannot_be_mutated_after_construction(self):
        result = ToolResult(
            request_id="cmd_001",
            tool="set_hvac_temperature",
            status="success",
            message_for_user="ok",
            vehicle_state_delta={"hvac.front.temperature_c": 24},
        )

        with self.assertRaises(TypeError):
            result.vehicle_state_delta["hvac.front.temperature_c"] = 25

    def test_tool_result_makes_defensive_copy_of_state_delta(self):
        delta = {"hvac.front.temperature_c": 24}
        result = ToolResult(
            request_id="cmd_001",
            tool="set_hvac_temperature",
            status="success",
            message_for_user="ok",
            vehicle_state_delta=delta,
        )

        delta["hvac.front.temperature_c"] = 25

        self.assertEqual(result.vehicle_state_delta["hvac.front.temperature_c"], 24)

    def test_tool_result_asdict_serializes_state_delta_as_plain_dict(self):
        result = ToolResult(
            request_id="cmd_001",
            tool="set_hvac_temperature",
            status="success",
            message_for_user="ok",
            vehicle_state_delta={"hvac.front.temperature_c": 24},
        )

        serialized = asdict(result)

        self.assertEqual(
            serialized["vehicle_state_delta"],
            {"hvac.front.temperature_c": 24},
        )
        self.assertIs(type(serialized["vehicle_state_delta"]), dict)

    def test_vehicle_state_defaults_are_safe_for_mvp(self):
        state = VehicleState()

        self.assertEqual(state.speed_kph, 0)
        self.assertEqual(state.gear, "P")
        self.assertTrue(state.driver_present)

    def test_vehicle_state_remains_mutable(self):
        state = VehicleState()

        state.speed_kph = 35

        self.assertEqual(state.speed_kph, 35)

    def test_enum_string_values_match_api_values(self):
        self.assertEqual(
            {item.name: item.value for item in IntentType},
            {
                "VEHICLE_CONTROL": "vehicle_control",
                "VEHICLE_QUERY": "vehicle_query",
                "ONLINE_QA": "online_qa",
                "MANUAL_QA": "manual_qa",
                "CHAT": "chat",
                "COMPOUND_TASK": "compound_task",
            },
        )
        self.assertEqual(
            {item.name: item.value for item in RiskLevel},
            {
                "LOW": "low",
                "MEDIUM": "medium",
                "HIGH": "high",
                "BLOCKED": "blocked",
            },
        )
        self.assertEqual(
            {item.name: item.value for item in GatewayDecisionType},
            {
                "ALLOW": "allow",
                "CONFIRM": "confirm",
                "REJECT": "reject",
            },
        )
        self.assertEqual(
            {item.name: item.value for item in DialogueState},
            {
                "IDLE": "idle",
                "WAKE_DETECTED": "wake_detected",
                "LISTENING": "listening",
                "UNDERSTANDING": "understanding",
                "PLANNING": "planning",
                "AWAITING_CONFIRM": "awaiting_confirm",
                "EXECUTING_TOOL": "executing_tool",
                "SPEAKING": "speaking",
                "INTERRUPTED": "interrupted",
                "DEGRADED": "degraded",
                "LOCAL_BASIC_INTENT": "local_basic_intent",
                "FAILED": "failed",
            },
        )


if __name__ == "__main__":
    unittest.main()

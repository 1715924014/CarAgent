import unittest

from car_agent.models import ToolPlan, IntentType, RiskLevel, VehicleState
from car_agent.vehicle_simulator import VehicleSimulator


class VehicleSimulatorTest(unittest.TestCase):
    def test_sets_hvac_temperature(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_001", plan)

        self.assertEqual(result.request_id, "cmd_001")
        self.assertEqual(result.tool, "set_hvac_temperature")
        self.assertEqual(result.status, "success")
        self.assertEqual(
            dict(result.vehicle_state_delta),
            {"hvac.front.temperature_c": 24},
        )
        self.assertEqual(simulator.state.hvac_temperature_c, 24)

    def test_opens_passenger_window(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="open_window",
            args={"position": "passenger", "percentage": 30},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_002", plan)

        self.assertEqual(result.request_id, "cmd_002")
        self.assertEqual(result.tool, "open_window")
        self.assertEqual(result.status, "success")
        self.assertEqual(
            dict(result.vehicle_state_delta),
            {"windows.passenger.percent": 30},
        )
        self.assertEqual(simulator.state.passenger_window_percent, 30)

    def test_navigates_to_target(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="navigate_to",
            args={"target": "Shanghai Hongqiao Railway Station"},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )

        result = simulator.execute("cmd_003", plan)

        self.assertEqual(result.request_id, "cmd_003")
        self.assertEqual(result.tool, "navigate_to")
        self.assertEqual(result.status, "success")
        self.assertEqual(
            dict(result.vehicle_state_delta),
            {"navigation.target": "Shanghai Hongqiao Railway Station"},
        )
        self.assertEqual(
            simulator.state.navigation_target,
            "Shanghai Hongqiao Railway Station",
        )

    def test_plays_media(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="play_media",
            args={"query": "lo-fi driving playlist"},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )

        result = simulator.execute("cmd_004", plan)

        self.assertEqual(result.request_id, "cmd_004")
        self.assertEqual(result.tool, "play_media")
        self.assertEqual(result.status, "success")
        self.assertEqual(
            dict(result.vehicle_state_delta),
            {"media.query": "lo-fi driving playlist"},
        )
        self.assertEqual(simulator.state.media, "lo-fi driving playlist")

    def test_unknown_execution_returns_failure(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="unknown_tool",
            args={},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_005", plan)

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.reason_code, "UNKNOWN_EXECUTOR")


if __name__ == "__main__":
    unittest.main()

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

    def test_query_vehicle_state_reports_state_without_mutating(self):
        state = VehicleState(
            speed_kph=42,
            gear="D",
            network_available=False,
            cabin_temperature_c=24,
            hvac_temperature_c=22,
            passenger_window_percent=15,
            media="news",
            navigation_target="office",
            tire_pressure_alert=True,
            rear_left_tire_kpa=205,
        )
        simulator = VehicleSimulator(state)
        plan = ToolPlan(
            intent=IntentType.VEHICLE_QUERY,
            tool="query_vehicle_state",
            args={},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )

        result = simulator.execute("cmd_005", plan)

        self.assertEqual(result.request_id, "cmd_005")
        self.assertEqual(result.tool, "query_vehicle_state")
        self.assertEqual(result.status, "success")
        self.assertEqual(
            dict(result.vehicle_state_delta),
            {
                "speed_kph": 42,
                "gear": "D",
                "driver_present": True,
                "network_available": False,
                "cabin_temperature_c": 24,
                "hvac_temperature_c": 22,
                "hvac_fan_speed": 2,
                "passenger_window_percent": 15,
                "media": "news",
                "navigation_target": "office",
                "tire_pressure_alert": True,
                "rear_left_tire_kpa": 205,
            },
        )
        self.assertIn("当前车速 42 km/h", result.message_for_user)
        self.assertEqual(simulator.state, state)

    def test_unknown_execution_returns_failure(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="unknown_tool",
            args={},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_006", plan)

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.reason_code, "UNKNOWN_EXECUTOR")


if __name__ == "__main__":
    unittest.main()

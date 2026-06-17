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

        self.assertEqual(result.status, "success")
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

        self.assertEqual(result.vehicle_state_delta["windows.passenger.percent"], 30)

    def test_unknown_execution_returns_failure(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="unknown_tool",
            args={},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_003", plan)

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.reason_code, "UNKNOWN_EXECUTOR")


if __name__ == "__main__":
    unittest.main()

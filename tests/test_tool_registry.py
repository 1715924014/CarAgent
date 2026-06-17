import unittest

from car_agent.models import RiskLevel
from car_agent.tool_registry import ToolRegistry, ValidationError


class ToolRegistryTest(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry.default()

    def test_known_tool_has_risk_level(self):
        metadata = self.registry.get("open_window")

        self.assertEqual(metadata.risk_level, RiskLevel.MEDIUM)
        self.assertTrue(metadata.requires_local_gate)

    def test_unknown_tool_is_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("start_engine", {})

        self.assertEqual(str(ctx.exception), "UNKNOWN_TOOL")

    def test_open_window_validates_percentage_bounds(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "passenger", "percentage": 101})

        self.assertEqual(str(ctx.exception), "ARG_OUT_OF_RANGE:percentage")

    def test_hvac_temperature_validates_range(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("set_hvac_temperature", {"zone": "front", "temperature_c": 5})

        self.assertEqual(str(ctx.exception), "ARG_OUT_OF_RANGE:temperature_c")

    def test_query_vehicle_state_accepts_empty_args(self):
        self.registry.validate("query_vehicle_state", {})


if __name__ == "__main__":
    unittest.main()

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

    def test_metadata_args_are_immutable(self):
        metadata = self.registry.get("open_window")

        with self.assertRaises(AttributeError):
            metadata.args.clear()

    def test_open_window_requires_percentage(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "passenger"})

        self.assertEqual(str(ctx.exception), "MISSING_ARG:percentage")

    def test_open_window_rejects_percentage_type_mismatch(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "passenger", "percentage": "30"})

        self.assertEqual(str(ctx.exception), "ARG_TYPE:percentage")

    def test_open_window_rejects_bool_percentage(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "passenger", "percentage": True})

        self.assertEqual(str(ctx.exception), "ARG_TYPE:percentage")

    def test_open_window_rejects_position_enum_mismatch(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "roof", "percentage": 30})

        self.assertEqual(str(ctx.exception), "ARG_ENUM:position")

    def test_open_window_rejects_driver_position(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "driver", "percentage": 30})

        self.assertEqual(str(ctx.exception), "ARG_ENUM:position")

    def test_open_window_accepts_passenger_position(self):
        self.registry.validate("open_window", {"position": "passenger", "percentage": 30})

    def test_hvac_temperature_validates_range(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("set_hvac_temperature", {"zone": "front", "temperature_c": 5})

        self.assertEqual(str(ctx.exception), "ARG_OUT_OF_RANGE:temperature_c")

    def test_hvac_temperature_rejects_unknown_arg(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate(
                "set_hvac_temperature",
                {"zone": "front", "temperature_c": 24, "unexpected": True},
            )

        self.assertEqual(str(ctx.exception), "UNKNOWN_ARG:unexpected")

    def test_query_vehicle_state_accepts_empty_args(self):
        self.registry.validate("query_vehicle_state", {})

    def test_query_vehicle_state_rejects_unknown_arg(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("query_vehicle_state", {"unexpected": True})

        self.assertEqual(str(ctx.exception), "UNKNOWN_ARG:unexpected")

    def test_search_charging_stations_accepts_empty_args(self):
        self.registry.validate("search_charging_stations", {})

    def test_plan_trip_requires_destination(self):
        self.registry.validate("plan_trip", {"destination": "大理"})

        with self.assertRaises(ValidationError):
            self.registry.validate("plan_trip", {})

    def test_comfort_recommendation_accepts_symptom(self):
        self.registry.validate("recommend_comfort_action", {"symptom": "stuffy"})


if __name__ == "__main__":
    unittest.main()

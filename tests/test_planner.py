import os
import unittest
from unittest.mock import patch

from car_agent.models import IntentType, RiskLevel, ToolPlan
from car_agent.planner import (
    HybridPlanner,
    OpenAICompatiblePlanner,
    PlannerConfig,
    RuleBasedPlanner,
    build_planner_from_env,
)


class PlannerTest(unittest.TestCase):
    def test_rules_mode_does_not_require_api_key(self):
        with patch.dict(os.environ, {"CAR_AGENT_AGENT_MODE": "rules"}, clear=True):
            planner = build_planner_from_env()

        self.assertIsInstance(planner, RuleBasedPlanner)
        plan = planner.plan("\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6")
        self.assertEqual(plan.tool, "set_hvac_temperature")

    def test_hybrid_uses_valid_llm_plan(self):
        llm_plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="play_media",
            args={"query": "\u7235\u58eb\u4e50"},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )
        planner = HybridPlanner(
            primary=FakePlanner(llm_plan),
            fallback=RuleBasedPlanner(),
        )

        plan = planner.plan("\u653e\u70b9\u97f3\u4e50")

        self.assertEqual(plan.tool, "play_media")
        self.assertEqual(plan.args["query"], "\u7235\u58eb\u4e50")

    def test_hybrid_falls_back_for_invalid_llm_plan(self):
        invalid_plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="unknown_tool",
            args={},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )
        planner = HybridPlanner(
            primary=FakePlanner(invalid_plan),
            fallback=RuleBasedPlanner(),
        )

        plan = planner.plan("\u653e\u70b9\u8f7b\u97f3\u4e50")

        self.assertEqual(plan.tool, "play_media")

    def test_hybrid_falls_back_when_llm_raises(self):
        planner = HybridPlanner(primary=FailingPlanner(), fallback=RuleBasedPlanner())

        plan = planner.plan("\u4eca\u5929\u76ee\u7684\u5730\u5929\u6c14\u600e\u4e48\u6837")

        self.assertEqual(plan.tool, "search_weather")

    def test_openai_planner_disabled_without_key(self):
        config = PlannerConfig(mode="llm", api_key=None, base_url=None, model="gpt-4.1-mini")

        planner = OpenAICompatiblePlanner(config)

        self.assertFalse(planner.available)


class FakePlanner:
    def __init__(self, plan):
        self._plan = plan

    def plan(self, user_text):
        return self._plan


class FailingPlanner:
    def plan(self, user_text):
        raise RuntimeError("llm unavailable")


if __name__ == "__main__":
    unittest.main()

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
        self.assertEqual(planner.last_source, "llm")
        self.assertEqual(planner.last_error, "")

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
        self.assertEqual(planner.last_source, "rules_fallback")
        self.assertIn("UNKNOWN_TOOL", planner.last_error)

    def test_hybrid_falls_back_when_llm_raises(self):
        planner = HybridPlanner(primary=FailingPlanner(), fallback=RuleBasedPlanner())

        plan = planner.plan("\u4eca\u5929\u76ee\u7684\u5730\u5929\u6c14\u600e\u4e48\u6837")

        self.assertEqual(plan.tool, "search_weather")
        self.assertEqual(planner.last_source, "rules_fallback")
        self.assertIn("llm unavailable", planner.last_error)

    def test_hybrid_falls_back_when_model_client_raises_generic_exception(self):
        planner = HybridPlanner(primary=FailingApiPlanner(), fallback=RuleBasedPlanner())

        plan = planner.plan("\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6")

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(planner.last_source, "rules_fallback")
        self.assertIn("authentication failed", planner.last_error)

    def test_openai_planner_disabled_without_key(self):
        config = PlannerConfig(mode="llm", api_key=None, base_url=None, model="gpt-4.1-mini")

        planner = OpenAICompatiblePlanner(config)

        self.assertFalse(planner.available)

    def test_openai_planner_extracts_markdown_json_response(self):
        config = PlannerConfig(mode="llm", api_key="test-key", base_url="https://api.deepseek.com", model="deepseek-chat")
        planner = OpenAICompatiblePlanner(config)
        planner.available = True
        planner._client = FakeChatClient(
            "```json\n"
            '{"intent":"vehicle_control","tool":"set_hvac_temperature",'
            '"args":{"zone":"front","temperature_c":24},'
            '"risk_level":"medium","requires_local_gate":true,'
            '"user_confirmation_text":"我来把空调调到 24 度。"}'
            "\n```"
        )

        plan = planner.plan("\u628a\u7a7a\u8c03\u8c03\u5230 24 \u5ea6")

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(plan.args["temperature_c"], 24)
        self.assertEqual(planner.last_source, "llm")

    def test_openai_prompt_mentions_planning_must_not_navigate(self):
        config = PlannerConfig(mode="llm", api_key="test-key", base_url="https://api.deepseek.com", model="deepseek-v4-flash")
        planner = OpenAICompatiblePlanner(config)
        planner.available = True
        client = RecordingChatClient(
            '{"intent":"online_qa","tool":"plan_trip","args":{"destination":"大理"},'
            '"risk_level":"low","requires_local_gate":false,"user_confirmation_text":""}'
        )
        planner._client = client

        plan = planner.plan("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(plan.tool, "plan_trip")
        self.assertIn("planning", client.prompt.lower())
        self.assertIn("do not use navigate_to", client.prompt.lower())


class FakePlanner:
    def __init__(self, plan):
        self._plan = plan

    def plan(self, user_text):
        return self._plan


class FailingPlanner:
    def plan(self, user_text):
        raise RuntimeError("llm unavailable")


class FailingApiPlanner:
    def plan(self, user_text):
        raise Exception("authentication failed")


class FakeChatClient:
    def __init__(self, content):
        self._content = content

    def invoke(self, prompt):
        return type("FakeResponse", (), {"content": self._content})()


class RecordingChatClient:
    def __init__(self, content):
        self._content = content
        self.prompt = ""

    def invoke(self, prompt):
        self.prompt = prompt
        return type("FakeResponse", (), {"content": self._content})()


if __name__ == "__main__":
    unittest.main()

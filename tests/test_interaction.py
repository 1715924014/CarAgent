import unittest

from car_agent.interaction import (
    NeedAnalyzer,
    NeedCategory,
    ResponseStrategyType,
    RuleBasedActionPlanner,
)
from car_agent.models import VehicleState


class InteractionTest(unittest.TestCase):
    def setUp(self):
        self.analyzer = NeedAnalyzer()
        self.planner = RuleBasedActionPlanner()

    def test_classifies_trip_planning(self):
        need = self.analyzer.analyze("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(need.category, NeedCategory.TRIP_PLANNING)
        self.assertEqual(need.slots["destination"], "大理")
        self.assertFalse(need.needs_clarification)

    def test_classifies_direct_navigation(self):
        need = self.analyzer.analyze("导航到大理")

        self.assertEqual(need.category, NeedCategory.DIRECT_CONTROL)
        self.assertEqual(need.slots["destination"], "大理")

    def test_classifies_comfort_and_fatigue(self):
        comfort = self.analyzer.analyze("车里有点闷")
        fatigue = self.analyzer.analyze("我有点困，帮我提提神")

        self.assertEqual(comfort.category, NeedCategory.COMFORT)
        self.assertEqual(comfort.slots["symptom"], "stuffy")
        self.assertEqual(fatigue.category, NeedCategory.COMFORT)
        self.assertEqual(fatigue.slots["symptom"], "fatigue")

    def test_trip_planning_creates_advice_and_pending_navigation_suggestion(self):
        need = self.analyzer.analyze("我想要去大理游玩，帮我规划一下路线")
        decision = self.planner.decide(need, VehicleState())

        self.assertEqual(decision.strategy, ResponseStrategyType.SUGGEST_THEN_OFFER_ACTION)
        self.assertEqual(decision.info_tool, "plan_trip")
        self.assertEqual(decision.info_args["destination"], "大理")
        self.assertIsNotNone(decision.pending_suggestion)
        self.assertEqual(decision.pending_suggestion.tool, "navigate_to")
        self.assertEqual(decision.pending_suggestion.args["target"], "大理")

    def test_comfort_request_suggests_without_vehicle_mutation_plan(self):
        need = self.analyzer.analyze("车里有点闷")
        decision = self.planner.decide(need, VehicleState())

        self.assertEqual(decision.strategy, ResponseStrategyType.SUGGEST_THEN_OFFER_ACTION)
        self.assertEqual(decision.info_tool, "recommend_comfort_action")
        self.assertIsNotNone(decision.pending_suggestion)
        self.assertEqual(decision.pending_suggestion.tool, "open_window")


if __name__ == "__main__":
    unittest.main()

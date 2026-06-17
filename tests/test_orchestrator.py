import unittest

from car_agent.models import IntentType
from car_agent.orchestrator import Orchestrator


class OrchestratorTest(unittest.TestCase):
    def setUp(self):
        self.orchestrator = Orchestrator()

    def test_parses_hvac_command(self):
        plan = self.orchestrator.plan("把空调调到 24 度")

        self.assertEqual(plan.intent, IntentType.VEHICLE_CONTROL)
        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(plan.args["temperature_c"], 24)

    def test_parses_cold_comfort_command(self):
        plan = self.orchestrator.plan("我有点冷")

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(plan.args["temperature_c"], 25)

    def test_parses_window_command(self):
        plan = self.orchestrator.plan("打开副驾车窗一点")

        self.assertEqual(plan.tool, "open_window")
        self.assertEqual(plan.args["position"], "passenger")
        self.assertEqual(plan.args["percentage"], 30)

    def test_parses_manual_question(self):
        plan = self.orchestrator.plan("胎压报警是什么意思")

        self.assertEqual(plan.intent, IntentType.MANUAL_QA)
        self.assertEqual(plan.tool, "retrieve_vehicle_manual")

    def test_parses_weather_question(self):
        plan = self.orchestrator.plan("今天目的地天气怎么样")

        self.assertEqual(plan.intent, IntentType.ONLINE_QA)
        self.assertEqual(plan.tool, "search_weather")


if __name__ == "__main__":
    unittest.main()

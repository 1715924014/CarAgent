import unittest

from car_agent.models import IntentType, RiskLevel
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

    def test_routes_vehicle_state_query(self):
        for text in ("当前车辆状态怎么样", "车辆状态", "车况"):
            with self.subTest(text=text):
                plan = self.orchestrator.plan(text)

                self.assertEqual(plan.intent, IntentType.VEHICLE_QUERY)
                self.assertEqual(plan.tool, "query_vehicle_state")
                self.assertEqual(dict(plan.args), {})
                self.assertEqual(plan.risk_level, RiskLevel.LOW)
                self.assertFalse(plan.requires_local_gate)

    def test_routes_coolant_alarm_to_manual(self):
        plan = self.orchestrator.plan("冷却液报警是什么意思")

        self.assertEqual(plan.intent, IntentType.MANUAL_QA)
        self.assertEqual(plan.tool, "retrieve_vehicle_manual")

    def test_does_not_open_window_for_negated_command(self):
        plan = self.orchestrator.plan("不要打开车窗")

        self.assertNotEqual(plan.tool, "open_window")

    def test_does_not_open_window_for_troubleshooting_question(self):
        plan = self.orchestrator.plan("车窗打不开怎么办")

        self.assertNotEqual(plan.tool, "open_window")

    def test_parses_charging_station_navigation(self):
        plan = self.orchestrator.plan("导航到最近的充电站")

        self.assertEqual(plan.intent, IntentType.VEHICLE_CONTROL)
        self.assertEqual(plan.tool, "navigate_to")
        self.assertEqual(plan.args["target"], "最近的充电站")

    def test_parses_plain_charging_station_search(self):
        plan = self.orchestrator.plan("附近有充电站吗")

        self.assertEqual(plan.intent, IntentType.ONLINE_QA)
        self.assertEqual(plan.tool, "search_charging_stations")

    def test_parses_music_command(self):
        plan = self.orchestrator.plan("放点轻音乐")

        self.assertEqual(plan.intent, IntentType.VEHICLE_CONTROL)
        self.assertEqual(plan.tool, "play_media")

    def test_parses_weather_question(self):
        plan = self.orchestrator.plan("今天目的地天气怎么样")

        self.assertEqual(plan.intent, IntentType.ONLINE_QA)
        self.assertEqual(plan.tool, "search_weather")

    def test_unknown_text_falls_back_to_chat(self):
        plan = self.orchestrator.plan("随便聊两句")

        self.assertEqual(plan.intent, IntentType.CHAT)
        self.assertIsNone(plan.tool)


if __name__ == "__main__":
    unittest.main()

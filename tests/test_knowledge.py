import unittest

from car_agent.knowledge import KnowledgeService


class KnowledgeServiceTest(unittest.TestCase):
    def setUp(self):
        self.service = KnowledgeService()

    def test_weather_answer_is_short(self):
        answer = self.service.search_weather("目的地")

        self.assertIn("目的地", answer)
        self.assertLessEqual(len(answer), 80)

    def test_charging_station_answer_mentions_distance(self):
        answer = self.service.search_charging_stations()

        self.assertIn("2.3 公里", answer)
        self.assertIn("空闲桩", answer)

    def test_manual_answer_for_tire_pressure(self):
        answer = self.service.retrieve_vehicle_manual("胎压报警是什么意思")

        self.assertIn("胎压", answer)
        self.assertIn("车主手册", answer)

    def test_manual_answer_for_air_conditioning(self):
        answer = self.service.retrieve_vehicle_manual("空调怎么调")

        self.assertIn("空调温度", answer)
        self.assertIn("16 到 30 度", answer)

    def test_manual_unknown_answer_is_honest(self):
        answer = self.service.retrieve_vehicle_manual("飞行模式怎么打开")

        self.assertIn("没有在当前车辆资料中找到", answer)

    def test_manual_engine_alert_uses_unknown_answer(self):
        answer = self.service.retrieve_vehicle_manual("发动机报警是什么意思")

        self.assertIn("没有在当前车辆资料中找到", answer)
        self.assertNotIn("胎压报警", answer)

    def test_plan_trip_returns_advice_and_navigation_offer(self):
        message = self.service.plan_trip("大理")

        self.assertIn("大理", message)
        self.assertIn("路线", message)
        self.assertIn("导航", message)

    def test_recommend_comfort_action_for_fatigue(self):
        message = self.service.recommend_comfort_action("fatigue")

        self.assertIn("休息", message)
        self.assertIn("安全", message)


if __name__ == "__main__":
    unittest.main()

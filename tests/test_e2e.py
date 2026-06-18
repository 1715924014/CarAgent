import unittest

from car_agent.dialogue_runtime import DialogueRuntime
from car_agent.models import DialogueState, VehicleState


class EndToEndTest(unittest.TestCase):
    def test_mvp_scenarios(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=0))

        cases = [
            ("把空调调到 24 度", "空调已调到 24 度"),
            ("今天目的地天气怎么样", "目的地"),
            ("胎压报警是什么意思", "车主手册"),
            ("我有点冷", "空调已调到 25 度"),
            ("放点轻音乐", "开始播放轻音乐"),
        ]

        for user_text, expected in cases:
            with self.subTest(user_text=user_text):
                self.assertIn(expected, runtime.handle(user_text))

    def test_driving_window_command_stops_for_confirmation(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=50))

        response = runtime.handle("打开副驾车窗一点")

        self.assertIn("需要你再次确认", response)
        self.assertEqual(runtime.state, DialogueState.AWAITING_CONFIRM)

    def test_driving_window_confirmation_follow_up_executes_pending_command(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=50))

        first_response = runtime.handle("打开副驾车窗一点")
        second_response = runtime.handle("确认", user_confirmed=True)

        self.assertIn("需要你再次确认", first_response)
        self.assertEqual(runtime.state, DialogueState.IDLE)
        self.assertIn("passenger 车窗已打开到 30%", second_response)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 30)

    def test_navigation_to_nearest_charging_station_executes_vehicle_navigation(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=0))

        response = runtime.handle("导航到最近的充电站")

        self.assertEqual(runtime.state, DialogueState.IDLE)
        self.assertIn("最近的充电站", response)
        self.assertEqual(runtime.vehicle.state.navigation_target, "最近的充电站")


if __name__ == "__main__":
    unittest.main()

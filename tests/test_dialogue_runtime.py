import unittest

from car_agent.dialogue_runtime import DialogueRuntime
from car_agent.models import DialogueState, VehicleState


class DialogueRuntimeTest(unittest.TestCase):
    def test_successful_hvac_flow(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=0))

        response = runtime.handle("把空调调到 24 度")

        self.assertEqual(runtime.state, DialogueState.IDLE)
        self.assertIn("空调已调到 24 度", response)

    def test_window_flow_requires_confirmation_when_driving(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=40))

        response = runtime.handle("打开副驾车窗一点")

        self.assertEqual(runtime.state, DialogueState.AWAITING_CONFIRM)
        self.assertIn("需要你再次确认", response)

    def test_confirmation_follow_up_executes_pending_window_plan(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=40))

        first_response = runtime.handle("打开副驾车窗一点")
        second_response = runtime.handle("确认", user_confirmed=True)

        self.assertEqual(runtime.state, DialogueState.IDLE)
        self.assertIn("passenger 车窗已打开到 30%", second_response)
        self.assertIn("需要你再次确认", first_response)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 30)

    def test_confirmation_flag_without_pending_plan_does_not_authorize_fresh_command(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=40))

        response = runtime.handle("打开副驾车窗一点", user_confirmed=True)

        self.assertEqual(runtime.state, DialogueState.AWAITING_CONFIRM)
        self.assertIn("需要你再次确认", response)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 0)

    def test_confirm_after_execution_does_not_repeat_stale_pending_plan(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=40))

        runtime.handle("打开副驾车窗一点")
        runtime.handle("确认", user_confirmed=True)
        runtime.vehicle.state.passenger_window_percent = 0

        response = runtime.handle("确认", user_confirmed=True)

        self.assertEqual(runtime.state, DialogueState.IDLE)
        self.assertIn("我在", response)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 0)

    def test_rejected_invalid_hvac_does_not_block_next_valid_command(self):
        runtime = DialogueRuntime(vehicle_state=VehicleState(speed_kph=0))

        rejected = runtime.handle("把空调调到 5 度")
        accepted = runtime.handle("把空调调到 24 度")

        self.assertEqual(runtime.state, DialogueState.IDLE)
        self.assertIn("参数不符合车辆安全规则", rejected)
        self.assertIn("空调已调到 24 度", accepted)
        self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 24)

    def test_manual_question_returns_manual_answer(self):
        runtime = DialogueRuntime()

        response = runtime.handle("胎压报警是什么意思")

        self.assertIn("车主手册", response)

    def test_weather_question_returns_weather_answer(self):
        runtime = DialogueRuntime()

        response = runtime.handle("今天目的地天气怎么样")

        self.assertIn("目的地", response)

    def test_weather_and_manual_do_not_mutate_vehicle_state(self):
        initial = VehicleState(
            speed_kph=40,
            cabin_temperature_c=23,
            hvac_temperature_c=21,
            passenger_window_percent=10,
            media="jazz",
            navigation_target="home",
            tire_pressure_alert=True,
            rear_left_tire_kpa=210,
        )
        runtime = DialogueRuntime(vehicle_state=initial)

        runtime.handle("胎压报警是什么意思")
        runtime.handle("今天目的地天气怎么样")

        self.assertEqual(runtime.vehicle.state.speed_kph, 40)
        self.assertEqual(runtime.vehicle.state.cabin_temperature_c, 23)
        self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 21)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 10)
        self.assertEqual(runtime.vehicle.state.media, "jazz")
        self.assertEqual(runtime.vehicle.state.navigation_target, "home")
        self.assertTrue(runtime.vehicle.state.tire_pressure_alert)
        self.assertEqual(runtime.vehicle.state.rear_left_tire_kpa, 210)


if __name__ == "__main__":
    unittest.main()

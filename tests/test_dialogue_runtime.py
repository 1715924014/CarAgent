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

    def test_manual_question_returns_manual_answer(self):
        runtime = DialogueRuntime()

        response = runtime.handle("胎压报警是什么意思")

        self.assertIn("车主手册", response)

    def test_weather_question_returns_weather_answer(self):
        runtime = DialogueRuntime()

        response = runtime.handle("今天目的地天气怎么样")

        self.assertIn("目的地", response)


if __name__ == "__main__":
    unittest.main()

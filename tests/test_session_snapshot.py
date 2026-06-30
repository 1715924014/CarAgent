import json
import unittest
from datetime import UTC, datetime

from car_agent.interaction import PendingSuggestion
from car_agent.models import DialogueState, IntentType, RiskLevel, ToolPlan, VehicleState
from car_agent.session_snapshot import SessionSnapshot, SnapshotValidationError


class SessionSnapshotTest(unittest.TestCase):
    def test_json_round_trip_preserves_runtime_state(self):
        snapshot = SessionSnapshot(
            schema_version=1,
            session_id="session-1",
            dialogue_state=DialogueState.AWAITING_CONFIRM,
            vehicle_state=VehicleState(speed_kph=50, hvac_temperature_c=24),
            pending_plan=ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="open_window",
                args={"position": "passenger", "percentage": 30},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text="确认打开车窗？",
            ),
            pending_suggestion=PendingSuggestion(
                kind="navigation",
                tool="navigate_to",
                args={"target": "大理"},
                message="是否开始导航？",
            ),
            command_counter=7,
            updated_at=datetime(2026, 6, 30, 8, 0, tzinfo=UTC),
        )

        restored = SessionSnapshot.from_json(snapshot.to_json())

        self.assertEqual(restored, snapshot)
        self.assertIsInstance(restored.dialogue_state, DialogueState)
        self.assertIsInstance(restored.pending_plan.intent, IntentType)
        self.assertIsInstance(restored.pending_plan.risk_level, RiskLevel)
        self.assertEqual(
            dict(restored.pending_plan.args),
            {"position": "passenger", "percentage": 30},
        )
        self.assertEqual(dict(restored.pending_suggestion.args), {"target": "大理"})

    def test_json_uses_plain_values_and_preserves_unicode(self):
        snapshot = SessionSnapshot(
            schema_version=1,
            session_id="session-2",
            dialogue_state=DialogueState.IDLE,
            vehicle_state=VehicleState(),
            pending_plan=None,
            pending_suggestion=PendingSuggestion(
                kind="navigation",
                tool="navigate_to",
                args={"target": "大理"},
                message="开始导航到大理",
            ),
            command_counter=0,
            updated_at=datetime(2026, 6, 30, 9, 0, tzinfo=UTC),
        )

        encoded = snapshot.to_json()
        payload = json.loads(encoded)

        self.assertIn("大理", encoded)
        self.assertEqual(payload["dialogue_state"], "idle")
        self.assertEqual(payload["pending_suggestion"]["args"], {"target": "大理"})

    def test_rejects_unsupported_schema_version(self):
        with self.assertRaisesRegex(SnapshotValidationError, "schema version"):
            SessionSnapshot.from_json(json.dumps({"schema_version": 99}))

    def test_rejects_malformed_snapshot(self):
        with self.assertRaisesRegex(SnapshotValidationError, "malformed session snapshot"):
            SessionSnapshot.from_json("not-json")


if __name__ == "__main__":
    unittest.main()

import sqlite3
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from car_agent.models import DialogueState, VehicleState
from car_agent.session_repository import SQLiteSessionRepository
from car_agent.session_snapshot import SessionSnapshot, SnapshotValidationError


class SQLiteSessionRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "nested" / "sessions.db"

    def tearDown(self):
        self.temp_dir.cleanup()

    def at(self, hour):
        return datetime(2026, 6, 30, hour, 0, tzinfo=UTC)

    def snapshot(self, session_id, hour, speed):
        return SessionSnapshot(
            schema_version=1,
            session_id=session_id,
            dialogue_state=DialogueState.IDLE,
            vehicle_state=VehicleState(speed_kph=speed),
            pending_plan=None,
            pending_suggestion=None,
            command_counter=0,
            updated_at=self.at(hour),
        )

    def test_save_load_and_replace_snapshot(self):
        repository = SQLiteSessionRepository(self.db_path)
        repository.save(self.snapshot("s1", hour=8, speed=10))
        repository.save(self.snapshot("s1", hour=9, speed=20))

        loaded = repository.load("s1")

        self.assertEqual(loaded.vehicle_state.speed_kph, 20)
        self.assertEqual(repository.count(self.at(hour=8)), 1)
        self.assertTrue(self.db_path.exists())

    def test_load_returns_none_for_unknown_session(self):
        repository = SQLiteSessionRepository(self.db_path)

        self.assertIsNone(repository.load("missing"))

    def test_delete_expired_removes_only_old_sessions(self):
        repository = SQLiteSessionRepository(self.db_path)
        repository.save(self.snapshot("old", hour=7, speed=0))
        repository.save(self.snapshot("fresh", hour=9, speed=0))

        deleted = repository.delete_expired(self.at(hour=8))

        self.assertEqual(deleted, 1)
        self.assertIsNone(repository.load("old"))
        self.assertIsNotNone(repository.load("fresh"))
        self.assertEqual(repository.count(self.at(hour=8)), 1)

    def test_load_rejects_malformed_snapshot(self):
        repository = SQLiteSessionRepository(self.db_path)
        connection = sqlite3.connect(self.db_path)
        try:
            with connection:
                connection.execute(
                    "INSERT INTO sessions(session_id, snapshot_json, updated_at) VALUES (?, ?, ?)",
                    ("broken", "not-json", self.at(hour=9).isoformat()),
                )
        finally:
            connection.close()

        with self.assertRaises(SnapshotValidationError):
            repository.load("broken")


if __name__ == "__main__":
    unittest.main()

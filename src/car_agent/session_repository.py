from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, Protocol

from car_agent.session_snapshot import SessionSnapshot


class SessionRepository(Protocol):
    def load(self, session_id: str) -> SessionSnapshot | None: ...

    def save(self, snapshot: SessionSnapshot) -> None: ...

    def delete_expired(self, cutoff: datetime) -> int: ...

    def count(self, cutoff: datetime) -> int: ...


class SQLiteSessionRepository:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS sessions ("
                "session_id TEXT PRIMARY KEY, "
                "snapshot_json TEXT NOT NULL, "
                "updated_at TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0)
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def load(self, session_id: str) -> SessionSnapshot | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT snapshot_json FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return None if row is None else SessionSnapshot.from_json(row[0])

    def save(self, snapshot: SessionSnapshot) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO sessions(session_id, snapshot_json, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET "
                "snapshot_json = excluded.snapshot_json, updated_at = excluded.updated_at",
                (
                    snapshot.session_id,
                    snapshot.to_json(),
                    snapshot.updated_at.isoformat(),
                ),
            )

    def delete_expired(self, cutoff: datetime) -> int:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM sessions WHERE updated_at < ?",
                (cutoff.isoformat(),),
            )
            return cursor.rowcount

    def count(self, cutoff: datetime) -> int:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM sessions WHERE updated_at >= ?",
                (cutoff.isoformat(),),
            ).fetchone()
        return int(row[0])

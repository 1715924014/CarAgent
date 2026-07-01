from __future__ import annotations

import os
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from car_agent.graph_runtime import CarAgentGraphRuntime, GraphRunResult
from car_agent.models import VehicleState
from car_agent.session_repository import SessionRepository, SQLiteSessionRepository
from car_agent.session_snapshot import SessionSnapshot


class SessionStoreError(RuntimeError):
    code = "session_error"
    user_message = "会话处理失败，请稍后重试。"


class SessionRestoreError(SessionStoreError):
    code = "session_restore_failed"
    user_message = "会话恢复失败，请重新开始会话。"


class SessionPersistenceError(SessionStoreError):
    code = "session_persist_failed"
    user_message = "会话保存失败，请稍后重试。"


class SessionExecutionError(SessionStoreError):
    code = "session_execution_failed"
    user_message = "会话执行失败，请稍后重试。"


@dataclass
class _CachedSession:
    runtime: CarAgentGraphRuntime
    updated_at: datetime


@dataclass
class _LockEntry:
    lock: Any
    users: int = 0


class SessionStore:
    def __init__(
        self,
        repository: SessionRepository | None = None,
        ttl: timedelta = timedelta(hours=24),
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        runtime_factory: Callable[
            [VehicleState | None],
            CarAgentGraphRuntime,
        ] = CarAgentGraphRuntime,
        runtime_restorer: Callable[
            [SessionSnapshot],
            CarAgentGraphRuntime,
        ] = CarAgentGraphRuntime.from_snapshot,
    ):
        if ttl.total_seconds() <= 0:
            raise ValueError("session TTL must be positive")
        self.repository = repository or SQLiteSessionRepository(
            os.getenv("CAR_AGENT_SESSION_DB", ".car_agent/sessions.db")
        )
        self.ttl = ttl
        self.clock = clock
        self.runtime_factory = runtime_factory
        self.runtime_restorer = runtime_restorer
        self._sessions: dict[str, _CachedSession] = {}
        self._locks: dict[str, _LockEntry] = {}
        self._guard = threading.RLock()

    def resolve_session_id(self, session_id: str | None) -> str:
        return session_id or str(uuid4())

    @contextmanager
    def _session_lock(self, session_id: str) -> Iterator[None]:
        with self._guard:
            entry = self._locks.setdefault(
                session_id,
                _LockEntry(threading.RLock()),
            )
            entry.users += 1
        try:
            with entry.lock:
                yield
        finally:
            with self._guard:
                entry.users -= 1
                if entry.users == 0 and session_id not in self._sessions:
                    self._locks.pop(session_id, None)

    def _cleanup(self, now: datetime) -> None:
        cutoff = now - self.ttl
        try:
            self.repository.delete_expired(cutoff)
        except Exception as exc:
            raise SessionPersistenceError() from exc
        with self._guard:
            expired = [
                key
                for key, item in self._sessions.items()
                if item.updated_at < cutoff
            ]
            for key in expired:
                self._sessions.pop(key, None)
                entry = self._locks.get(key)
                if entry is not None and entry.users == 0:
                    self._locks.pop(key, None)

    def _load_runtime(
        self,
        session_id: str,
        now: datetime,
    ) -> CarAgentGraphRuntime:
        cutoff = now - self.ttl
        with self._guard:
            cached = self._sessions.get(session_id)
            if cached is not None and cached.updated_at >= cutoff:
                return cached.runtime
        try:
            snapshot = self.repository.load(session_id)
        except Exception as exc:
            raise SessionRestoreError() from exc
        if snapshot is not None and snapshot.updated_at >= cutoff:
            try:
                return self.runtime_restorer(snapshot)
            except Exception as exc:
                raise SessionRestoreError() from exc
        return self.runtime_factory(None)

    @staticmethod
    def _merge_vehicle_patch(
        runtime: CarAgentGraphRuntime,
        patch: Mapping[str, Any],
    ) -> None:
        values = asdict(runtime.vehicle.state)
        values.update(patch)
        runtime.vehicle.state = VehicleState(**values)

    def _discard(self, session_id: str) -> None:
        with self._guard:
            self._sessions.pop(session_id, None)

    def _persist(
        self,
        session_id: str,
        runtime: CarAgentGraphRuntime,
        now: datetime,
    ) -> None:
        try:
            self.repository.save(runtime.snapshot(session_id, now))
        except Exception as exc:
            self._discard(session_id)
            raise SessionPersistenceError() from exc

    def run_turn(
        self,
        session_id: str,
        text: str,
        user_confirmed: bool,
        vehicle_patch: Mapping[str, Any],
    ) -> GraphRunResult:
        with self._session_lock(session_id):
            now = self.clock()
            self._cleanup(now)
            runtime = self._load_runtime(session_id, now)
            self._merge_vehicle_patch(runtime, vehicle_patch)
            try:
                result = runtime.invoke(text, user_confirmed=user_confirmed)
            except Exception as exc:
                self._discard(session_id)
                raise SessionExecutionError() from exc
            completed_at = self.clock()
            self._persist(session_id, runtime, completed_at)
            with self._guard:
                self._sessions[session_id] = _CachedSession(
                    runtime,
                    completed_at,
                )
            return result

    def stream_turn(
        self,
        session_id: str,
        text: str,
        user_confirmed: bool,
        vehicle_patch: Mapping[str, Any],
    ) -> Iterator[tuple[str, GraphRunResult | None]]:
        with self._session_lock(session_id):
            now = self.clock()
            self._cleanup(now)
            runtime = self._load_runtime(session_id, now)
            self._merge_vehicle_patch(runtime, vehicle_patch)
            try:
                for event, result in runtime.stream(
                    text,
                    user_confirmed=user_confirmed,
                ):
                    if event == "result":
                        completed_at = self.clock()
                        self._persist(session_id, runtime, completed_at)
                        with self._guard:
                            self._sessions[session_id] = _CachedSession(
                                runtime,
                                completed_at,
                            )
                    yield event, result
            except SessionStoreError:
                raise
            except Exception as exc:
                self._discard(session_id)
                raise SessionExecutionError() from exc

    def count(self) -> int:
        now = self.clock()
        self._cleanup(now)
        try:
            return self.repository.count(now - self.ttl)
        except Exception as exc:
            raise SessionRestoreError() from exc


def build_session_store_from_env() -> SessionStore:
    raw_ttl = os.getenv("CAR_AGENT_SESSION_TTL_SECONDS", "86400")
    try:
        ttl_seconds = int(raw_ttl)
    except ValueError as exc:
        raise ValueError(
            "CAR_AGENT_SESSION_TTL_SECONDS must be a positive integer"
        ) from exc
    if ttl_seconds <= 0:
        raise ValueError(
            "CAR_AGENT_SESSION_TTL_SECONDS must be a positive integer"
        )
    return SessionStore(
        SQLiteSessionRepository(
            os.getenv("CAR_AGENT_SESSION_DB", ".car_agent/sessions.db")
        ),
        ttl=timedelta(seconds=ttl_seconds),
    )

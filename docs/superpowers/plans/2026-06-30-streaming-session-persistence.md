# Streaming and Session Persistence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver node-level LangGraph SSE streaming, durable SQLite sessions with a 24-hour idle TTL, partial vehicle-state merging, and a dashboard that executes each turn exactly once.

**Architecture:** `CarAgentGraphRuntime` owns graph execution and portable snapshots; `SessionStore` serializes same-session turns and persists them through a vendor-neutral `SessionRepository`; `SQLiteSessionRepository` is the first durable adapter. FastAPI exposes synchronous and streaming views of the same turn pipeline, while the dashboard consumes only the streaming endpoint.

**Tech Stack:** Python 3.12, LangGraph, FastAPI, Pydantic, standard-library `sqlite3`, vanilla JavaScript, `unittest`.

---

## File Structure

- Create `src/car_agent/session_snapshot.py`: versioned JSON snapshot model and explicit codecs for domain values.
- Create `src/car_agent/session_repository.py`: repository protocol and SQLite adapter.
- Modify `src/car_agent/graph_runtime.py`: shared finalization, native graph streaming, snapshot export and restore.
- Replace `src/car_agent/session.py`: session locks, runtime cache, TTL cleanup, persistence, and partial state merging.
- Modify `src/car_agent/api.py`: app factory, shared response serialization, persisted synchronous turns, streamed SSE results and errors.
- Modify `src/car_agent/static/app.js`: one `/chat/stream` request per turn and incremental SSE handling.
- Modify `src/car_agent/static/index.html`: correct the response-inspector source label.
- Modify `.gitignore`: ignore `.car_agent/` runtime data.
- Modify `README.md`: document SQLite and TTL configuration plus SSE event contract.
- Create `tests/test_session_snapshot.py`: snapshot codec coverage.
- Create `tests/test_session_repository.py`: SQLite persistence and expiration coverage.
- Create `tests/test_session.py`: restoration, merge, TTL, and locking coverage.
- Modify `tests/test_graph_runtime.py`: true incremental streaming and snapshot restoration coverage.
- Modify `tests/test_api.py`: persisted app factory, complete SSE result, restart recovery, and failure coverage.
- Modify `tests/test_dashboard.py`: dashboard single-stream contract coverage.

### Task 1: Versioned Session Snapshot Codec

**Files:**
- Create: `src/car_agent/session_snapshot.py`
- Create: `tests/test_session_snapshot.py`

- [ ] **Step 1: Write failing round-trip and validation tests**

Create `tests/test_session_snapshot.py` with real domain values:

```python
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
        self.assertEqual(dict(restored.pending_plan.args), {"position": "passenger", "percentage": 30})

    def test_rejects_unsupported_schema_version(self):
        payload = json.dumps({"schema_version": 99})

        with self.assertRaisesRegex(SnapshotValidationError, "schema version"):
            SessionSnapshot.from_json(payload)

    def test_rejects_malformed_snapshot(self):
        with self.assertRaises(SnapshotValidationError):
            SessionSnapshot.from_json("not-json")
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m unittest tests.test_session_snapshot -v`

Expected: import failure because `car_agent.session_snapshot` does not exist.

- [ ] **Step 3: Implement the explicit snapshot codec**

Create `src/car_agent/session_snapshot.py` with these public types and codecs:

```python
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from car_agent.interaction import PendingSuggestion
from car_agent.models import DialogueState, IntentType, RiskLevel, ToolPlan, VehicleState


CURRENT_SCHEMA_VERSION = 1


class SnapshotValidationError(ValueError):
    pass


@dataclass(frozen=True)
class SessionSnapshot:
    schema_version: int
    session_id: str
    dialogue_state: DialogueState
    vehicle_state: VehicleState
    pending_plan: ToolPlan | None
    pending_suggestion: PendingSuggestion | None
    command_counter: int
    updated_at: datetime

    def to_json(self) -> str:
        payload = {
            "schema_version": self.schema_version,
            "session_id": self.session_id,
            "dialogue_state": self.dialogue_state.value,
            "vehicle_state": asdict(self.vehicle_state),
            "pending_plan": _plan_to_dict(self.pending_plan),
            "pending_suggestion": _suggestion_to_dict(self.pending_suggestion),
            "command_counter": self.command_counter,
            "updated_at": self.updated_at.isoformat(),
        }
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def from_json(cls, value: str) -> "SessionSnapshot":
        try:
            payload = json.loads(value)
            if not isinstance(payload, dict):
                raise TypeError("snapshot must be an object")
            if payload.get("schema_version") != CURRENT_SCHEMA_VERSION:
                raise SnapshotValidationError("unsupported snapshot schema version")
            return cls(
                schema_version=CURRENT_SCHEMA_VERSION,
                session_id=str(payload["session_id"]),
                dialogue_state=DialogueState(payload["dialogue_state"]),
                vehicle_state=VehicleState(**payload["vehicle_state"]),
                pending_plan=_plan_from_dict(payload.get("pending_plan")),
                pending_suggestion=_suggestion_from_dict(payload.get("pending_suggestion")),
                command_counter=int(payload["command_counter"]),
                updated_at=datetime.fromisoformat(payload["updated_at"]),
            )
        except SnapshotValidationError:
            raise
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise SnapshotValidationError("malformed session snapshot") from exc


def _plan_to_dict(plan: ToolPlan | None) -> dict[str, Any] | None:
    if plan is None:
        return None
    return {
        "intent": plan.intent.value,
        "tool": plan.tool,
        "args": dict(plan.args),
        "risk_level": plan.risk_level.value,
        "requires_local_gate": plan.requires_local_gate,
        "user_confirmation_text": plan.user_confirmation_text,
    }


def _plan_from_dict(payload: dict[str, Any] | None) -> ToolPlan | None:
    if payload is None:
        return None
    return ToolPlan(
        intent=IntentType(payload["intent"]),
        tool=payload.get("tool"),
        args=payload.get("args", {}),
        risk_level=RiskLevel(payload["risk_level"]),
        requires_local_gate=bool(payload["requires_local_gate"]),
        user_confirmation_text=str(payload.get("user_confirmation_text", "")),
    )


def _suggestion_to_dict(suggestion: PendingSuggestion | None) -> dict[str, Any] | None:
    if suggestion is None:
        return None
    return {
        "kind": suggestion.kind,
        "tool": suggestion.tool,
        "args": dict(suggestion.args),
        "message": suggestion.message,
    }


def _suggestion_from_dict(payload: dict[str, Any] | None) -> PendingSuggestion | None:
    if payload is None:
        return None
    return PendingSuggestion(
        kind=str(payload["kind"]),
        tool=str(payload["tool"]),
        args=dict(payload["args"]),
        message=str(payload["message"]),
    )
```

- [ ] **Step 4: Run tests and verify GREEN**

Run: `python -m unittest tests.test_session_snapshot -v`

Expected: 3 tests pass.

- [ ] **Step 5: Commit the snapshot codec**

```bash
git add src/car_agent/session_snapshot.py tests/test_session_snapshot.py
git commit -m "feat: add portable session snapshots"
```

### Task 2: SQLite Session Repository

**Files:**
- Create: `src/car_agent/session_repository.py`
- Create: `tests/test_session_repository.py`
- Modify: `.gitignore`

- [ ] **Step 1: Write failing repository tests**

Create tests using `tempfile.TemporaryDirectory` and a helper that builds snapshots at fixed UTC times. Cover:

```python
def test_save_load_and_replace_snapshot(self):
    repository = SQLiteSessionRepository(self.db_path)
    repository.save(self.snapshot("s1", hour=8, speed=10))
    repository.save(self.snapshot("s1", hour=9, speed=20))

    loaded = repository.load("s1")

    self.assertEqual(loaded.vehicle_state.speed_kph, 20)
    self.assertEqual(repository.count(self.at(hour=8)), 1)

def test_delete_expired_removes_only_old_sessions(self):
    repository = SQLiteSessionRepository(self.db_path)
    repository.save(self.snapshot("old", hour=7, speed=0))
    repository.save(self.snapshot("fresh", hour=9, speed=0))

    deleted = repository.delete_expired(self.at(hour=8))

    self.assertEqual(deleted, 1)
    self.assertIsNone(repository.load("old"))
    self.assertIsNotNone(repository.load("fresh"))
```

Also insert malformed JSON directly through `sqlite3` and assert `load()` raises `SnapshotValidationError` rather than returning `None`.

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m unittest tests.test_session_repository -v`

Expected: import failure because `car_agent.session_repository` does not exist.

- [ ] **Step 3: Implement the repository protocol and SQLite adapter**

Create `src/car_agent/session_repository.py` with:

```python
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Protocol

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
        with self._connect() as connection:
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

    def load(self, session_id: str) -> SessionSnapshot | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT snapshot_json FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return None if row is None else SessionSnapshot.from_json(row[0])

    def save(self, snapshot: SessionSnapshot) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO sessions(session_id, snapshot_json, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET "
                "snapshot_json = excluded.snapshot_json, updated_at = excluded.updated_at",
                (snapshot.session_id, snapshot.to_json(), snapshot.updated_at.isoformat()),
            )

    def delete_expired(self, cutoff: datetime) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM sessions WHERE updated_at < ?",
                (cutoff.isoformat(),),
            )
            return cursor.rowcount

    def count(self, cutoff: datetime) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM sessions WHERE updated_at >= ?",
                (cutoff.isoformat(),),
            ).fetchone()
        return int(row[0])
```

Add `.car_agent/` to `.gitignore`.

- [ ] **Step 4: Run repository tests and verify GREEN**

Run: `python -m unittest tests.test_session_repository -v`

Expected: all repository tests pass and no database file appears in `git status`.

- [ ] **Step 5: Commit the repository adapter**

```bash
git add .gitignore src/car_agent/session_repository.py tests/test_session_repository.py
git commit -m "feat: persist sessions in sqlite"
```

### Task 3: Runtime Snapshot Restore and Native LangGraph Streaming

**Files:**
- Modify: `src/car_agent/graph_runtime.py:33-123`
- Modify: `tests/test_graph_runtime.py`

- [ ] **Step 1: Write failing runtime snapshot and incremental streaming tests**

Add tests that prove state restoration and temporal streaming behavior:

```python
from datetime import UTC, datetime

def test_snapshot_restores_pending_confirmation_and_counter(self):
    runtime = CarAgentGraphRuntime(vehicle_state=VehicleState(speed_kph=50))
    runtime.invoke("打开副驾车窗一点")
    snapshot = runtime.snapshot("session-1", datetime(2026, 6, 30, tzinfo=UTC))

    restored = CarAgentGraphRuntime.from_snapshot(snapshot)
    result = restored.invoke("确认", user_confirmed=True)

    self.assertEqual(restored.vehicle.state.passenger_window_percent, 30)
    self.assertEqual(snapshot.command_counter, 0)
    self.assertEqual(restored._counter, 1)

def test_stream_emits_progress_before_vehicle_mutation(self):
    runtime = CarAgentGraphRuntime()
    stream = runtime.stream("把空调调到 24 度")

    first_event, first_result = next(stream)

    self.assertEqual(first_event, "understanding")
    self.assertIsNone(first_result)
    self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 26)

    remaining = list(stream)
    self.assertEqual([event for event, _ in remaining], ["planning", "safety", "tool", "final", "result"])
    self.assertEqual(remaining[-1][1].vehicle_state.hvac_temperature_c, 24)
```

- [ ] **Step 2: Run targeted tests and verify RED**

Run: `python -m unittest tests.test_graph_runtime.CarAgentGraphRuntimeTest.test_snapshot_restores_pending_confirmation_and_counter tests.test_graph_runtime.CarAgentGraphRuntimeTest.test_stream_emits_progress_before_vehicle_mutation -v`

Expected: failures because `snapshot()` and `from_snapshot()` do not exist and current `stream()` completes the turn before yielding.

- [ ] **Step 3: Refactor invoke finalization and implement snapshot support**

In `graph_runtime.py`, import `datetime`, `Iterator`, and `SessionSnapshot`. Add:

```python
def snapshot(self, session_id: str, updated_at: datetime) -> SessionSnapshot:
    return SessionSnapshot(
        schema_version=1,
        session_id=session_id,
        dialogue_state=self.state,
        vehicle_state=VehicleState(**asdict(self.vehicle.state)),
        pending_plan=self._pending_plan,
        pending_suggestion=self._pending_suggestion,
        command_counter=self._counter,
        updated_at=updated_at,
    )

@classmethod
def from_snapshot(cls, snapshot: SessionSnapshot, **kwargs) -> "CarAgentGraphRuntime":
    runtime = cls(vehicle_state=VehicleState(**asdict(snapshot.vehicle_state)), **kwargs)
    runtime.state = snapshot.dialogue_state
    runtime._pending_plan = snapshot.pending_plan
    runtime._pending_suggestion = snapshot.pending_suggestion
    runtime._counter = snapshot.command_counter
    return runtime

def _initial_state(self, user_text: str, user_confirmed: bool) -> CarAgentGraphState:
    return {
        "user_text": user_text,
        "user_confirmed": user_confirmed,
        "vehicle_state": self.vehicle.state,
        "pending_plan": self._pending_plan,
        "events": [],
        "dialogue_state": self.state,
        "pending_confirmation": False,
        "pending_suggestion": self._pending_suggestion,
    }

def _next_config(self) -> dict:
    self._graph_turn += 1
    return {"configurable": {"thread_id": f"car-agent-runtime-{id(self)}-{self._graph_turn}"}}

def _apply_graph_result(self, state: CarAgentGraphState) -> GraphRunResult:
    self.state = state["dialogue_state"]
    self._pending_plan = state.get("pending_plan")
    self._pending_suggestion = state.get("pending_suggestion")
    return GraphRunResult(
        message=state.get("message", ""),
        dialogue_state=self.state,
        pending_confirmation=bool(state.get("pending_confirmation", False)),
        vehicle_state=self.vehicle.state,
        events=tuple(state.get("events", [])),
        planner_source=getattr(self.planner, "last_source", ""),
        planner_error=getattr(self.planner, "last_error", ""),
        need_category=self._resolve_need_category(state),
        response_strategy=getattr(state.get("interaction_decision"), "strategy", ""),
        pending_suggestion=self._pending_suggestion is not None,
    )
```

Rewrite `invoke()` to call `_initial_state()`, `_next_config()`, `_graph.invoke()`, and `_apply_graph_result()`.

- [ ] **Step 4: Replace replay streaming with LangGraph v2 streaming**

Implement:

```python
def stream(self, user_text: str, user_confirmed: bool = False) -> Iterator[tuple[str, GraphRunResult | None]]:
    latest_state: CarAgentGraphState | None = None
    emitted_count = 0
    for part in self._graph.stream(
        self._initial_state(user_text, user_confirmed),
        config=self._next_config(),
        stream_mode=("updates", "values"),
        version="v2",
    ):
        if part["type"] != "values":
            continue
        latest_state = part["data"]
        events = latest_state.get("events", [])
        while emitted_count < len(events):
            yield events[emitted_count], None
            emitted_count += 1
    if latest_state is None:
        raise RuntimeError("LangGraph stream completed without a final state")
    yield "result", self._apply_graph_result(latest_state)
```

- [ ] **Step 5: Run graph tests and verify GREEN**

Run: `python -m unittest tests.test_graph_runtime -v`

Expected: all graph runtime tests pass, including exact event order and single vehicle mutation.

- [ ] **Step 6: Commit runtime streaming**

```bash
git add src/car_agent/graph_runtime.py tests/test_graph_runtime.py
git commit -m "feat: stream langgraph node progress"
```

### Task 4: Durable SessionStore, TTL, Partial Merge, and Locks

**Files:**
- Replace: `src/car_agent/session.py`
- Create: `tests/test_session.py`

- [ ] **Step 1: Write failing persistence, merge, TTL, and locking tests**

Use a temporary SQLite repository and an injected mutable UTC clock. Add these behaviors:

```python
def test_new_store_restores_pending_confirmation(self):
    first = SessionStore(self.repository, clock=self.clock)
    session_id = first.resolve_session_id(None)
    first.run_turn(session_id, "打开副驾车窗一点", False, {"speed_kph": 50})

    second = SessionStore(self.repository, clock=self.clock)
    result = second.run_turn(session_id, "确认", True, {})

    self.assertEqual(result.vehicle_state.passenger_window_percent, 30)

def test_partial_vehicle_patch_preserves_existing_state(self):
    store = SessionStore(self.repository, clock=self.clock)
    session_id = store.resolve_session_id(None)
    store.run_turn(session_id, "把空调调到 24 度", False, {})

    result = store.run_turn(session_id, "当前车辆状态怎么样", False, {"speed_kph": 50})

    self.assertEqual(result.vehicle_state.speed_kph, 50)
    self.assertEqual(result.vehicle_state.hvac_temperature_c, 24)

def test_idle_session_expires_after_ttl(self):
    store = SessionStore(self.repository, ttl=timedelta(hours=24), clock=self.clock)
    session_id = store.resolve_session_id(None)
    store.run_turn(session_id, "把空调调到 24 度", False, {})
    self.now += timedelta(hours=25)

    result = store.run_turn(session_id, "当前车辆状态怎么样", False, {})

    self.assertEqual(result.vehicle_state.hvac_temperature_c, 26)
```

For locking, use a blocking planner with two `threading.Event` objects. Start two turns for the same session in a `ThreadPoolExecutor`; assert the second planner call does not begin before the first releases. Add a separate two-session test asserting both planner calls can enter before either releases.

Use this concrete planner helper in `tests/test_session.py`:

```python
class BlockingPlanner:
    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self._guard = threading.Lock()
        self.calls = 0
        self.active = 0
        self.max_active = 0

    def plan(self, user_text):
        with self._guard:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.entered.set()
        self.release.wait(timeout=5)
        with self._guard:
            self.active -= 1
        return ToolPlan(
            intent=IntentType.CHAT,
            tool=None,
            args={"text": user_text},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )
```

Construct the store with `runtime_factory=lambda state: CarAgentGraphRuntime(vehicle_state=state, planner=planner)`. For the same-session test, launch the second future only after `planner.entered` is set, assert `planner.calls == 1`, then set `release`. For the two-session test, use a planner whose `entered` event is set when `calls == 2`, assert that event becomes set before release, then assert `max_active == 2`.

Add configuration validation:

```python
def test_rejects_non_positive_ttl_configuration(self):
    with patch.dict("os.environ", {"CAR_AGENT_SESSION_TTL_SECONDS": "0"}, clear=True):
        with self.assertRaisesRegex(ValueError, "positive integer"):
            build_session_store_from_env()
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python -m unittest tests.test_session -v`

Expected: failures because the current store has no repository, TTL, turn methods, or locks.

- [ ] **Step 3: Implement store errors, cache entries, and configuration**

Replace `session.py` with a store that defines:

```python
class SessionStoreError(RuntimeError):
    code = "session_error"
    user_message = "会话处理失败，请稍后重试。"

class SessionRestoreError(SessionStoreError):
    code = "session_restore_failed"
    user_message = "会话恢复失败，请重新开始会话。"

class SessionPersistenceError(SessionStoreError):
    code = "session_persist_failed"
    user_message = "会话保存失败，请稍后重试。"

@dataclass
class _CachedSession:
    runtime: CarAgentGraphRuntime
    updated_at: datetime

@dataclass
class _LockEntry:
    lock: threading.RLock
    users: int = 0
```

The constructor must accept `repository`, `ttl=timedelta(hours=24)`, `clock=lambda: datetime.now(UTC)`, `runtime_factory`, and `runtime_restorer`. Validate `ttl.total_seconds() > 0`.

```python
def __init__(
    self,
    repository: SessionRepository,
    ttl: timedelta = timedelta(hours=24),
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    runtime_factory: Callable[[VehicleState | None], CarAgentGraphRuntime] = CarAgentGraphRuntime,
    runtime_restorer: Callable[[SessionSnapshot], CarAgentGraphRuntime] = CarAgentGraphRuntime.from_snapshot,
):
    if ttl.total_seconds() <= 0:
        raise ValueError("session TTL must be positive")
    self.repository = repository
    self.ttl = ttl
    self.clock = clock
    self.runtime_factory = runtime_factory
    self.runtime_restorer = runtime_restorer
    self._sessions: dict[str, _CachedSession] = {}
    self._locks: dict[str, _LockEntry] = {}
    self._guard = threading.RLock()
```

Add `build_session_store_from_env()`:

```python
def build_session_store_from_env() -> SessionStore:
    path = os.getenv("CAR_AGENT_SESSION_DB", ".car_agent/sessions.db")
    raw_ttl = os.getenv("CAR_AGENT_SESSION_TTL_SECONDS", "86400")
    try:
        ttl_seconds = int(raw_ttl)
    except ValueError as exc:
        raise ValueError("CAR_AGENT_SESSION_TTL_SECONDS must be a positive integer") from exc
    if ttl_seconds <= 0:
        raise ValueError("CAR_AGENT_SESSION_TTL_SECONDS must be a positive integer")
    return SessionStore(
        SQLiteSessionRepository(path),
        ttl=timedelta(seconds=ttl_seconds),
    )
```

- [ ] **Step 4: Implement locking, restoration, cleanup, and partial merge**

Use a guard lock for `_sessions` and `_locks`, and one reference-counted `threading.RLock` per session. Add this context manager so a lock cannot be removed while a request holds or waits for it:

```python
@contextmanager
def _session_lock(self, session_id: str) -> Iterator[None]:
    with self._guard:
        entry = self._locks.setdefault(session_id, _LockEntry(threading.RLock()))
        entry.users += 1
    try:
        with entry.lock:
            yield
    finally:
        with self._guard:
            entry.users -= 1
            if entry.users == 0 and session_id not in self._sessions:
                self._locks.pop(session_id, None)
```

The remaining core helpers must have these exact semantics:

```python
def resolve_session_id(self, session_id: str | None) -> str:
    return session_id or str(uuid4())

def _merge_vehicle_patch(self, runtime: CarAgentGraphRuntime, patch: Mapping[str, Any]) -> None:
    values = asdict(runtime.vehicle.state)
    values.update(patch)
    runtime.vehicle.state = VehicleState(**values)

def _persist(self, session_id: str, runtime: CarAgentGraphRuntime, now: datetime) -> None:
    try:
        self.repository.save(runtime.snapshot(session_id, now))
    except Exception as exc:
        with self._guard:
            self._sessions.pop(session_id, None)
        raise SessionPersistenceError() from exc

def _cleanup(self, now: datetime) -> None:
    cutoff = now - self.ttl
    self.repository.delete_expired(cutoff)
    with self._guard:
        expired = [key for key, item in self._sessions.items() if item.updated_at < cutoff]
        for key in expired:
            self._sessions.pop(key, None)
            entry = self._locks.get(key)
            if entry is not None and entry.users == 0:
                self._locks.pop(key, None)
```

`_load_runtime()` must prefer an unexpired cache entry, then load and restore an unexpired repository snapshot, otherwise create a new runtime.

```python
def _load_runtime(self, session_id: str, now: datetime) -> CarAgentGraphRuntime:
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
```

- [ ] **Step 5: Implement turn-oriented public methods**

```python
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
        result = runtime.invoke(text, user_confirmed=user_confirmed)
        completed_at = self.clock()
        self._persist(session_id, runtime, completed_at)
        with self._guard:
            self._sessions[session_id] = _CachedSession(runtime, completed_at)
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
        for event, result in runtime.stream(text, user_confirmed=user_confirmed):
            if event == "result":
                completed_at = self.clock()
                self._persist(session_id, runtime, completed_at)
                with self._guard:
                    self._sessions[session_id] = _CachedSession(runtime, completed_at)
            yield event, result

def count(self) -> int:
    now = self.clock()
    self._cleanup(now)
    return self.repository.count(now - self.ttl)
```

Wrap repository load and snapshot validation failures in `SessionRestoreError`.

- [ ] **Step 6: Run session tests and verify GREEN**

Run: `python -m unittest tests.test_session -v`

Expected: restoration, merge, TTL, same-session serialization, and cross-session concurrency tests pass.

- [ ] **Step 7: Commit the durable store**

```bash
git add src/car_agent/session.py tests/test_session.py
git commit -m "feat: coordinate durable session turns"
```

### Task 5: FastAPI App Factory and Complete SSE Result

**Files:**
- Modify: `src/car_agent/api.py:18-135`
- Modify: `tests/test_api.py`

- [ ] **Step 1: Isolate every API test with a temporary store**

Change `ApiTest.setUp()` to create a temporary directory, SQLite repository, `SessionStore`, and `TestClient(create_app(store))`. Add `tearDown()` to close the temporary directory. This prevents the global database from leaking state between tests.

```python
def setUp(self):
    self.temp_dir = tempfile.TemporaryDirectory()
    self.db_path = Path(self.temp_dir.name) / "sessions.db"
    self.repository = SQLiteSessionRepository(self.db_path)
    self.store = SessionStore(self.repository)
    self.client = TestClient(create_app(self.store))

def tearDown(self):
    self.temp_dir.cleanup()

def stream_events(self, payload):
    with self.client.stream("POST", "/chat/stream", json=payload) as response:
        body = response.read().decode("utf-8")
    self.assertEqual(response.status_code, 200)
    parsed = []
    for block in body.strip().split("\n\n"):
        lines = block.splitlines()
        event = next(line[6:].strip() for line in lines if line.startswith("event:"))
        data = json.loads(next(line[5:].strip() for line in lines if line.startswith("data:")))
        parsed.append((event, data))
    return parsed
```

- [ ] **Step 2: Write failing SSE, restart, merge, and persistence-error tests**

Add tests that parse SSE blocks into `(event, data)` pairs and assert:

```python
def test_chat_stream_returns_complete_result_after_progress(self):
    events = self.stream_events({"text": "导航到最近的充电站"})

    names = [name for name, _ in events]
    result = next(data for name, data in events if name == "result")

    self.assertEqual(names, ["session", "understanding", "planning", "safety", "tool", "final", "result"])
    self.assertEqual(result["vehicle_state"]["navigation_target"], "最近的充电站")

def test_session_survives_app_reconstruction(self):
    first = self.client.post("/chat", json={"text": "把空调调到 24 度"}).json()
    second_client = TestClient(create_app(SessionStore(SQLiteSessionRepository(self.db_path))))

    restored = second_client.post(
        "/chat",
        json={"session_id": first["session_id"], "text": "当前车辆状态怎么样"},
    ).json()

    self.assertEqual(restored["vehicle_state"]["hvac_temperature_c"], 24)

def test_partial_vehicle_payload_does_not_reset_persisted_state(self):
    first = self.client.post("/chat", json={"text": "把空调调到 24 度"}).json()
    restored = self.client.post(
        "/chat",
        json={
            "session_id": first["session_id"],
            "text": "当前车辆状态怎么样",
            "vehicle_state": {"speed_kph": 50},
        },
    ).json()

    self.assertEqual(restored["vehicle_state"]["speed_kph"], 50)
    self.assertEqual(restored["vehicle_state"]["hvac_temperature_c"], 24)
```

Use a repository whose `save()` raises and assert the stream includes `error` with `code == "session_persist_failed"` and does not include `result`.

```python
class FailingSaveRepository:
    def __init__(self, delegate):
        self.delegate = delegate

    def load(self, session_id):
        return self.delegate.load(session_id)

    def save(self, snapshot):
        raise OSError("disk unavailable")

    def delete_expired(self, cutoff):
        return self.delegate.delete_expired(cutoff)

    def count(self, cutoff):
        return self.delegate.count(cutoff)

def test_stream_emits_error_when_persistence_fails(self):
    client = TestClient(create_app(SessionStore(FailingSaveRepository(self.repository))))
    with client.stream("POST", "/chat/stream", json={"text": "hello"}) as response:
        body = response.read().decode("utf-8")

    self.assertIn("event: error", body)
    self.assertIn("session_persist_failed", body)
    self.assertNotIn("event: result", body)
```

- [ ] **Step 3: Run API tests and verify RED**

Run: `python -m unittest tests.test_api -v`

Expected: failures because `create_app`, persisted turns, and final SSE results do not exist.

- [ ] **Step 4: Implement the app factory and shared response serializer**

Refactor `api.py` around:

```python
def _vehicle_patch(payload: VehicleStatePayload | None) -> dict:
    return {} if payload is None else payload.model_dump(exclude_none=True)

def _chat_response(session_id: str, result: GraphRunResult) -> ChatResponse:
    return ChatResponse(
        session_id=session_id,
        message=result.message,
        dialogue_state=result.dialogue_state.value,
        pending_confirmation=result.pending_confirmation,
        vehicle_state=asdict(result.vehicle_state),
        events=list(result.events),
        planner_source=result.planner_source,
        planner_error=result.planner_error,
        need_category=result.need_category,
        response_strategy=result.response_strategy,
        pending_suggestion=result.pending_suggestion,
    )

def create_app(store: SessionStore | None = None) -> FastAPI:
    active_store = store or build_session_store_from_env()
    application = FastAPI(title="CarAgent LangGraph API", version="0.3.0")
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @application.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        session_id = active_store.resolve_session_id(request.session_id)
        try:
            result = active_store.run_turn(
                session_id,
                request.text,
                request.user_confirmed,
                _vehicle_patch(request.vehicle_state),
            )
        except SessionStoreError as exc:
            raise HTTPException(status_code=503, detail=exc.user_message) from exc
        return _chat_response(session_id, result)

    @application.get("/runtime/config", response_model=RuntimeConfigResponse)
    def runtime_config() -> RuntimeConfigResponse:
        return RuntimeConfigResponse(
            agent_mode=os.getenv("CAR_AGENT_AGENT_MODE", "rules").strip().lower() or "rules",
            api_key_configured=bool(os.getenv("OPENAI_API_KEY")),
            base_url=os.getenv("OPENAI_BASE_URL", ""),
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            active_sessions=active_store.count(),
        )

    return application

app = create_app()
```

Inside `/chat`, resolve the ID, call `active_store.run_turn(...)`, and translate `SessionStoreError` to `HTTPException(status_code=503, detail=exc.user_message)`.

- [ ] **Step 5: Implement SSE around `stream_turn()`**

The endpoint generator must follow this structure:

```python
session_id = active_store.resolve_session_id(request.session_id)

def iter_events() -> Iterator[str]:
    yield _sse("session", {"session_id": session_id})
    try:
        for event, result in active_store.stream_turn(
            session_id,
            request.text,
            request.user_confirmed,
            _vehicle_patch(request.vehicle_state),
        ):
            if event == "result" and result is not None:
                yield _sse("result", _chat_response(session_id, result).model_dump())
            else:
                yield _sse(event, {"message": event})
    except SessionStoreError as exc:
        yield _sse("error", {"code": exc.code, "message": exc.user_message})
```

Keep `/chat` backward compatible and keep `/runtime/config.active_sessions` sourced from `active_store.count()`.

- [ ] **Step 6: Run API and existing integration tests**

Run: `python -m unittest tests.test_api tests.test_e2e tests.test_dialogue_runtime -v`

Expected: all tests pass; SSE includes exactly one complete result and existing synchronous behavior is unchanged.

- [ ] **Step 7: Commit API integration**

```bash
git add src/car_agent/api.py tests/test_api.py
git commit -m "feat: persist fastapi chat sessions"
```

### Task 6: Dashboard Single-Request Streaming

**Files:**
- Modify: `src/car_agent/static/app.js:94-158`
- Modify: `src/car_agent/static/index.html:107-111`
- Modify: `tests/test_dashboard.py`

- [ ] **Step 1: Write failing dashboard contract tests**

Replace the current single-call assertion with checks that JavaScript:

```python
def test_dashboard_uses_stream_as_the_only_turn_request(self):
    js = self.client.get("/static/app.js").text

    self.assertIn('fetch("/chat/stream"', js)
    self.assertNotIn('fetch("/chat"', js)
    self.assertIn('event === "result"', js)
    self.assertIn('event === "error"', js)
    self.assertIn("TextDecoder", js)
```

Also assert `index.html` says the response snapshot comes from `POST /chat/stream`.

- [ ] **Step 2: Run dashboard tests and verify RED**

Run: `python -m unittest tests.test_dashboard -v`

Expected: failure because the dashboard still posts to `/chat` and renders events only after the response.

- [ ] **Step 3: Implement one streaming request and SSE parsing**

Replace `postChat()` and `renderTimelineFromEvents()` with:

```javascript
async function streamChat(text, confirmed) {
  const response = await fetch("/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({
      session_id: state.sessionId,
      text,
      user_confirmed: confirmed,
      vehicle_state: buildVehiclePayload(),
    }),
  });
  if (!response.ok || !response.body) {
    throw new Error(`POST /chat/stream failed: ${response.status}`);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";
    blocks.filter(Boolean).forEach(handleSseBlock);
    if (done) {
      if (buffer.trim()) handleSseBlock(buffer);
      break;
    }
  }
}

function handleSseBlock(block) {
  const lines = block.split("\n");
  const event = (lines.find((line) => line.startsWith("event:")) || "event: message").slice(6).trim();
  const dataText = (lines.find((line) => line.startsWith("data:")) || "data: {}").slice(5).trim();
  const data = JSON.parse(dataText);
  if (event === "session") {
    state.sessionId = data.session_id;
    el.sessionBadge.textContent = `session: ${state.sessionId.slice(0, 8)}`;
  } else if (event === "result") {
    applyResponse(data);
    appendMessage("agent", data.message);
  } else if (event === "error") {
    throw new Error(data.message || "会话处理失败，请稍后重试。");
  } else {
    addTimeline(event, data.message || event);
    highlightFlow(event);
  }
}
```

Because exceptions thrown inside `forEach` propagate synchronously, `sendTurn()` can catch stream errors. Change `sendTurn()` to `await streamChat(text, confirmed)` and remove the second response-processing path.

- [ ] **Step 4: Update the inspector source label**

Change `来自 POST /chat` to `来自 POST /chat/stream` in `index.html`.

- [ ] **Step 5: Run dashboard and API tests**

Run: `python -m unittest tests.test_dashboard tests.test_api -v`

Expected: all tests pass and source scanning confirms one turn endpoint.

- [ ] **Step 6: Commit dashboard streaming**

```bash
git add src/car_agent/static/app.js src/car_agent/static/index.html tests/test_dashboard.py
git commit -m "feat: stream dashboard turns once"
```

### Task 7: Documentation and End-to-End Verification

**Files:**
- Modify: `README.md:60-105`
- Test: all `tests/`

- [ ] **Step 1: Document persistence and SSE configuration**

Add these documented defaults and event semantics to README:

```text
CAR_AGENT_SESSION_DB=.car_agent/sessions.db
CAR_AGENT_SESSION_TTL_SECONDS=86400
```

Document that `/chat/stream` emits `session`, path-dependent progress events, `final`, then `result`; `error` replaces `result` on failure. State that SQLite is the local durable implementation and the repository boundary is ready for future MySQL, while Redis is reserved for distributed caching, locks, and TTL.

- [ ] **Step 2: Run the full test suite**

Run: `python -m unittest discover -s tests -v`

Expected: every test passes with zero failures and zero errors.

- [ ] **Step 3: Run syntax and whitespace checks**

Run: `python -m compileall -q src tests`

Expected: exit code 0 with no output.

Run: `git diff --check`

Expected: exit code 0 with no whitespace errors.

- [ ] **Step 4: Verify real restart persistence and incremental SSE**

Start Uvicorn on a free local port with a temporary `CAR_AGENT_SESSION_DB`. Use an HTTP client to:

1. Set HVAC to 24 and save the returned session ID.
2. Stop and restart Uvicorn with the same database.
3. Query vehicle state using that session ID and verify HVAC remains 24.
4. Stream a navigation command and verify progress chunks arrive before `result`.
5. Confirm `result.vehicle_state.navigation_target` is updated exactly once.

Expected: all five checks pass.

- [ ] **Step 5: Verify the dashboard in the browser**

Open the local dashboard, set speed to 50, trigger `行驶中开窗`, and verify:

- Timeline entries appear progressively.
- The confirmation button enables after `final`/`result`.
- Confirming executes the window tool once.
- Vehicle state becomes 30%.
- Browser console has no errors or warnings.

- [ ] **Step 6: Commit documentation and final verified state**

```bash
git add README.md
git commit -m "docs: explain durable streaming sessions"
```

Record the final test count and manual verification results in the completion response.

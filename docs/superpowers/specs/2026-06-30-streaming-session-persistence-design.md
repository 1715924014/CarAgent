# Streaming and Session Persistence Design

## Goal

Make `/chat/stream` a single-request, genuinely incremental LangGraph execution path and make sessions durable, bounded, and recoverable with SQLite. Preserve clear adapter boundaries so MySQL can replace SQLite and Redis can later provide distributed caching, locking, and TTL.

## Scope

This change covers:

- LangGraph node-level SSE progress and a complete final result event.
- A shared turn execution path for `/chat` and `/chat/stream`.
- Durable session snapshots in SQLite.
- A 24-hour configurable idle TTL.
- Per-session concurrency control.
- Partial vehicle-state updates that preserve unspecified fields.
- A dashboard that uses one streaming request per turn.

It does not add MySQL or Redis clients now. It also does not persist compiled graphs, planner clients, locks, or LangGraph checkpointer internals.

## Chosen Approach

Use LangGraph's compiled graph streaming API with `updates` and `values` modes. Keep active `CarAgentGraphRuntime` objects in an in-process cache, but persist portable `SessionSnapshot` values through a `SessionRepository` interface. The first repository is SQLite.

This approach keeps the current local setup simple while creating explicit replacement points:

- `SQLiteSessionRepository` can later be replaced by `MySQLSessionRepository`.
- The in-memory runtime cache and per-session locks can later be backed by Redis.
- API and graph code depend on repository and store contracts, not a database vendor.

## Components

### CarAgentGraphRuntime

`CarAgentGraphRuntime` remains responsible for graph execution and vehicle behavior. It exposes:

- `invoke(text, user_confirmed)` for a complete synchronous turn.
- `stream(text, user_confirmed)` for incremental semantic events followed by a final `GraphRunResult`.
- `snapshot()` to export portable runtime state.
- `from_snapshot(snapshot, ...)` as the single factory for rebuilding runtime state.

Both execution methods use the same initial-state builder and the same final-state application logic. This prevents the synchronous and streaming paths from drifting.

Streaming uses the compiled LangGraph rather than replaying `result.events` after `invoke()`. The runtime tracks the latest full graph value, emits each new semantic event once, then applies the final graph state to the runtime.

### SessionSnapshot

The snapshot is a versioned JSON-compatible value, not a pickle of the runtime. Version 1 contains:

- `schema_version`
- `session_id`
- `dialogue_state`
- complete `vehicle_state`
- optional `pending_plan`
- optional `pending_suggestion`
- `command_counter`
- `updated_at`

Tool plans and suggestions are serialized as explicit dictionaries using their enum string values. Planner instances, compiled graphs, checkpointers, database connections, and locks are reconstructed at runtime.

### SessionRepository

The repository contract contains narrowly scoped operations:

- `load(session_id) -> SessionSnapshot | None`
- `save(snapshot) -> None`
- `delete_expired(cutoff) -> int`
- `count(cutoff) -> int`

`SQLiteSessionRepository` stores one row per session:

```sql
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    snapshot_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
```

SQLite uses transactions, WAL mode, and a busy timeout. The database path comes from `CAR_AGENT_SESSION_DB`, defaulting to `.car_agent/sessions.db`. Runtime database files are ignored by Git.

### SessionStore

`SessionStore` coordinates:

- The active runtime cache.
- One reentrant lock per session.
- Repository loading and saving.
- Idle expiration.
- Runtime creation and restoration.

The idle TTL comes from `CAR_AGENT_SESSION_TTL_SECONDS` and defaults to 86,400 seconds. Cleanup is lazy: store access and session counting remove expired cache entries and repository rows. A dedicated scheduler is unnecessary for this local application.

The store exposes `run_turn(...)` and `stream_turn(...)` so callers cannot obtain a runtime and forget to persist it. Synchronous and streaming turns hold the same session lock from state merge through persistence.

## Request Data Flow

1. Validate the FastAPI request.
2. Resolve or create the session identifier.
3. Acquire the session lock.
4. Reuse the cached runtime or restore it from SQLite.
5. Merge only supplied `vehicle_state` fields into the restored vehicle state.
6. Execute the LangGraph turn.
7. Persist the resulting snapshot in one SQLite transaction.
8. Return the synchronous response or complete the SSE stream.
9. Release the session lock.

Unspecified vehicle fields retain their existing values. A client changing only `speed_kph` must not reset HVAC, navigation, media, or window state.

## SSE Contract

`POST /chat/stream` is the dashboard's only request for a turn. Events are UTF-8 SSE records in this order:

1. `session`: contains `session_id`.
2. Semantic progress events such as `understanding`, `planning`, `safety`, and `tool`, emitted as their graph nodes complete.
3. `final`: indicates graph finalization.
4. `result`: contains the complete response payload currently returned by `/chat`.

The `result` event is sent only after the snapshot is persisted. Each semantic event is emitted at most once per turn. Branches may omit `safety` or `tool` when those nodes are not part of the selected graph path.

If execution or persistence fails before `result`, the stream emits an `error` event with a stable error code and a safe user-facing message, then closes. Internal exception details are logged but are not sent to the client.

The synchronous `/chat` endpoint remains supported for API clients and uses the same session and persistence pipeline.

## Dashboard Behavior

The dashboard switches from `/chat` to `/chat/stream` for interactive turns:

- `session` updates the session badge.
- Progress events update the timeline and flow-node highlights immediately.
- `result` updates dialogue state, vehicle state, diagnostics, confirmation controls, and the final assistant message.
- `error` shows the existing error line and restores enabled controls.

The dashboard never follows a streaming request with a second `/chat` request. This guarantees one graph execution and one possible vehicle mutation per user turn.

## Concurrency

Requests for different sessions may execute concurrently. Requests for the same session are serialized by a per-session lock, including the full SSE iterator lifetime. This prevents overlapping confirmations, stale snapshot overwrites, and duplicate state transitions.

Lock entries are removed when their sessions expire. The future Redis adapter may replace these local locks with distributed locks without changing API or graph contracts.

## Error Handling

- SQLite initialization failure stops application startup.
- Snapshot validation or restoration failure returns a session restore error; it does not silently create a blank session under the same identifier.
- Execution failure does not save a partial snapshot.
- Persistence failure does not emit a successful `result` event.
- Expired session identifiers start a new empty runtime using the same identifier and current request state.
- Validation failures remain FastAPI 422 responses before session execution.

## Configuration

```text
CAR_AGENT_SESSION_DB=.car_agent/sessions.db
CAR_AGENT_SESSION_TTL_SECONDS=86400
```

Invalid TTL values fail application startup with a clear configuration error. The database parent directory is created automatically.

## Testing

### Repository tests

- Save and load a snapshot round trip.
- Replace an existing snapshot atomically.
- Count only unexpired sessions.
- Delete sessions older than the cutoff.
- Reject malformed or unsupported snapshot versions.

### SessionStore tests

- Restore vehicle state, pending confirmation, pending suggestion, and command counter after a new store instance is created.
- Merge partial vehicle state without resetting unspecified values.
- Expire cache and repository state after 24 hours using an injected clock.
- Serialize concurrent turns for one session while allowing separate sessions to proceed independently.

### Graph streaming tests

- The first semantic event can be consumed before the complete turn finishes.
- Events follow the selected graph path and are not duplicated.
- The final result matches `invoke()` behavior.
- Confirmation and vehicle tools execute exactly once.

### API and dashboard tests

- SSE contains `session`, incremental progress, `final`, and complete `result` events.
- A session survives repository and store reconstruction.
- Persistence failures produce `error`, not `result`.
- `/chat` and `/chat/stream` share response semantics.
- Dashboard JavaScript performs one streaming request per turn and consumes `result`.
- Existing end-to-end vehicle, safety, information, and planning flows remain green.

## Migration Path

When MySQL is installed, add a repository implementation with the same snapshot contract and schema version. When Redis is installed, add cache and lock adapters while retaining the durable relational repository. No FastAPI route, SSE payload, graph node, or dashboard contract needs to change.

## Acceptance Criteria

- Progress events reach the client as LangGraph nodes complete, not after the full turn.
- The dashboard uses exactly one request and one graph execution per turn.
- Sessions survive service restart through SQLite.
- Idle sessions expire after the configured 24-hour default.
- Partial vehicle updates preserve all unspecified state.
- Same-session concurrent turns cannot overwrite one another.
- Existing synchronous API behavior remains compatible.
- The storage and cache boundaries can accept future MySQL and Redis adapters.

# CarAgent Project Documentation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create beginner-friendly operating and project guides, link them from README, then merge and push the complete streaming-session work.

**Architecture:** Keep README as the short entry point, put executable workflows in `docs/操作手册.md`, and put architecture and extension knowledge in `docs/项目说明.md`. Derive every command, endpoint, event, and configuration name from the current source and tests.

**Tech Stack:** Markdown, Mermaid, PowerShell, Python 3.12, FastAPI, LangGraph, SQLite, Git.

---

## File Structure

- Create `docs/操作手册.md`: installation, startup, operation, API examples, configuration, testing, and troubleshooting.
- Create `docs/项目说明.md`: architecture, module map, request and SSE flows, persistence, safety, testing, and extension guidance.
- Modify `README.md`: concise project entry, quick start, and links to both guides.

### Task 1: Verify Documentation Facts

**Files:**
- Read: `src/car_agent/api.py`
- Read: `src/car_agent/graph_runtime.py`
- Read: `src/car_agent/session.py`
- Read: `src/car_agent/session_repository.py`
- Read: `src/car_agent/static/app.js`
- Read: `pyproject.toml`
- Read: `requirements.txt`

- [ ] **Step 1: Extract public endpoints and configuration names**

Run:

```powershell
rg '(@application\.|os\.getenv|CAR_AGENT_|OPENAI_)' src/car_agent README.md
```

Expected: output includes `/chat`, `/chat/stream`, `/runtime/config`, `CAR_AGENT_SESSION_DB`, `CAR_AGENT_SESSION_TTL_SECONDS`, planner mode, model, key, and base URL settings.

- [ ] **Step 2: Extract the implemented SSE event contract**

Run:

```powershell
rg 'understanding|planning|safety|tool|final|result|session|error' src/car_agent tests/test_api.py
```

Expected: the API test confirms `session -> understanding -> planning -> safety -> tool -> final -> result` for a successful tool turn and a stable `error` event for session failures.

- [ ] **Step 3: Record the verified facts in working notes**

Use this exact checklist while drafting:

```text
Endpoints: /, /chat, /chat/stream, /runtime/config
Session defaults: .car_agent/sessions.db, idle TTL 86400 seconds
Planner modes: rules, hybrid, llm
Successful tool SSE: session, understanding, planning, safety, tool, final, result
Persistent boundary: SessionRepository protocol and SQLiteSessionRepository adapter
```

### Task 2: Write the Beginner Operating Guide

**Files:**
- Create: `docs/操作手册.md`

- [ ] **Step 1: Write installation and quick-start sections**

Include the exact PowerShell workflow:

```powershell
conda activate caragent
python -m pip install -r requirements.txt
python -m pip install -e . --no-build-isolation
$env:CAR_AGENT_AGENT_MODE="rules"
python -m uvicorn car_agent.api:app --host 127.0.0.1 --port 8000
```

Explain that the dashboard is at `http://127.0.0.1:8000/` and rules mode requires no API key.

- [ ] **Step 2: Add guided product scenarios**

Document these workflows with expected outcomes:

```text
把空调调到 24 度 -> HVAC state becomes 24
车速 50 km/h + 打开副驾车窗一点 -> awaiting confirmation -> 确认 -> window becomes 30%
导航到最近的充电站 -> navigation target is updated
当前车辆状态怎么样 -> state summary without vehicle mutation
```

- [ ] **Step 3: Add CLI and HTTP examples**

Include `python -m car_agent.cli`, a PowerShell `Invoke-RestMethod` example for `/chat`, and an SSE example using `curl.exe -N` against `/chat/stream`. Use JSON bodies matching `ChatRequest`.

- [ ] **Step 4: Add persistence and model configuration**

Document:

```powershell
$env:CAR_AGENT_SESSION_DB="D:\data\car-agent\sessions.db"
$env:CAR_AGENT_SESSION_TTL_SECONDS="86400"
$env:CAR_AGENT_AGENT_MODE="hybrid"
$env:OPENAI_API_KEY="<your-key>"
$env:OPENAI_BASE_URL="https://api.deepseek.com"
$env:OPENAI_MODEL="deepseek-chat"
```

State that MySQL and Redis are not yet runtime adapters; future migration should preserve the `SessionRepository` contract and use Redis for coordination/cache only after choosing a multi-process deployment model.

- [ ] **Step 5: Add testing and troubleshooting**

Include exact verification commands and diagnoses for port conflicts, missing editable install, ignored environment variables after server startup, API key/model fallback, malformed SQLite state, and session expiration.

### Task 3: Write the Project Guide

**Files:**
- Create: `docs/项目说明.md`

- [ ] **Step 1: Explain project scope and module ownership**

Create a table covering `api.py`, `graph_runtime.py`, `graph_state.py`, `interaction.py`, `planner.py`, `safety_gateway.py`, `tool_registry.py`, `vehicle_simulator.py`, `session.py`, `session_snapshot.py`, `session_repository.py`, `knowledge.py`, and `static/`.

- [ ] **Step 2: Add the main request-flow diagram**

Use this Mermaid structure and add concise prose below it:

```mermaid
flowchart LR
    U[用户或驾驶舱] --> A[FastAPI]
    A --> S[SessionStore]
    S --> G[CarAgentGraphRuntime]
    G --> I[需求识别]
    I --> P[Planner]
    P --> W[SafetyGateway]
    W --> T[ToolRegistry]
    T --> V[VehicleSimulator]
    G --> A
    A --> U
```

- [ ] **Step 3: Explain LangGraph and SSE flow**

Describe native node streaming, the successful event sequence, confirmation turns that stop before tool execution, and why the dashboard sends one `/chat/stream` request rather than calling both endpoints.

- [ ] **Step 4: Explain durable sessions**

Describe snapshots, schema versioning, SQLite WAL, idle TTL, partial vehicle-state merge, same-session serialization, different-session concurrency, restart recovery, and stable SSE error events.

- [ ] **Step 5: Explain extension workflows**

Give ordered steps for adding a vehicle tool, adding a knowledge intent, replacing SQLite with MySQL, and introducing Redis. Each workflow must name the files and tests that change.

### Task 4: Refresh README Navigation

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Make README the concise entry point**

Keep project positioning, core capabilities, installation, one startup command, one test command, and configuration summary. Remove duplicated long-form explanations that are covered by the two guides.

- [ ] **Step 2: Add prominent guide links**

Add these repository-relative links near the top:

```markdown
- [操作手册](docs/操作手册.md)：从安装到完整功能体验和故障排查。
- [项目说明](docs/项目说明.md)：理解架构、数据流、测试和扩展方式。
```

### Task 5: Validate and Commit Documentation

**Files:**
- Test: `README.md`
- Test: `docs/操作手册.md`
- Test: `docs/项目说明.md`

- [ ] **Step 1: Scan for unfinished markers and invalid local links**

Run a PowerShell script that parses Markdown links from all three files, skips HTTP links, resolves repository-relative targets, and exits nonzero if a target is missing. Also run:

```powershell
$markers = @(('T' + 'BD'), ('TO' + 'DO'), '待补充', '稍后填写')
Select-String -Path README.md, docs/操作手册.md, docs/项目说明.md -Pattern $markers
```

Expected: no unfinished markers and no missing local targets.

- [ ] **Step 2: Run project verification**

Run:

```powershell
python -m unittest discover -s tests
$env:PYTHONPYCACHEPREFIX = Join-Path $env:TEMP 'caragent-doc-compile-cache'
python -m compileall -q src tests
git diff --check
```

Expected: 146 tests pass and both remaining commands exit with code 0.

- [ ] **Step 3: Commit the documentation**

```powershell
git add README.md docs/操作手册.md docs/项目说明.md docs/superpowers/plans/2026-07-01-project-documentation.md
git commit -m "docs: add CarAgent user and project guides"
```

### Task 6: Merge, Verify, and Push

**Files:**
- Merge branch: `codex/streaming-session-persistence`
- Target branch: `feature/car-agent-mvp-inline`

- [ ] **Step 1: Update and merge from the main worktree**

Run from `D:\data\pycharmproject\CarAgent`:

```powershell
git status --short
git pull --ff-only origin feature/car-agent-mvp-inline
git merge --no-ff codex/streaming-session-persistence
```

Expected: the target worktree is clean before the operation and the merge completes without unresolved conflicts.

- [ ] **Step 2: Verify the merged result**

Run:

```powershell
python -m unittest discover -s tests
$env:PYTHONPYCACHEPREFIX = Join-Path $env:TEMP 'caragent-merged-compile-cache'
python -m compileall -q src tests
git status --short
```

Expected: 146 tests pass, compilation succeeds, and the target worktree is clean.

- [ ] **Step 3: Push the merged target branch**

```powershell
git push origin feature/car-agent-mvp-inline
```

Expected: `origin/feature/car-agent-mvp-inline` advances to the local merge commit.

- [ ] **Step 4: Clean up the owned worktree**

Run from the main repository only after merge, verification, and push succeed:

```powershell
git worktree remove D:\data\pycharmproject\CarAgent\.worktrees\streaming-session-persistence
git worktree prune
git branch -d codex/streaming-session-persistence
```

Expected: the temporary worktree and merged feature branch are removed without force.

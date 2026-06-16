# Car Agent MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable Python MVP that validates the car digital-human Agent loop: user input -> intent plan -> safety gateway -> simulated vehicle tool execution -> user-facing feedback.

**Architecture:** The MVP is a local, deterministic vertical slice. A rule-based orchestrator stands in for the cloud LLM, a safety gateway enforces vehicle-control rules, a vehicle simulator executes allowed tools, and knowledge services mock online/RAG answers. The design keeps interfaces close to the approved spec so real ASR/TTS, LLM, vehicle adapters, and RAG can replace the mocks later.

**Tech Stack:** Python 3 standard library, `unittest`, dataclasses, enums, in-memory tool registry, command-line demo.

---

## Scope Check

The approved design covers many production subsystems. This plan implements the first independently testable subsystem: the MVP vertical slice. It intentionally excludes real ASR/TTS, real LLM calls, real vehicle buses, real search APIs, persistent memory, and UI rendering. Those become follow-up plans after this slice proves the safety and execution contract.

## File Structure

Create this structure:

```text
src/car_agent/__init__.py
src/car_agent/models.py
src/car_agent/tool_registry.py
src/car_agent/safety_gateway.py
src/car_agent/vehicle_simulator.py
src/car_agent/knowledge.py
src/car_agent/orchestrator.py
src/car_agent/dialogue_runtime.py
src/car_agent/cli.py
tests/__init__.py
tests/test_models.py
tests/test_tool_registry.py
tests/test_safety_gateway.py
tests/test_vehicle_simulator.py
tests/test_knowledge.py
tests/test_orchestrator.py
tests/test_dialogue_runtime.py
tests/test_e2e.py
```

Responsibilities:

- `models.py`: shared enums and dataclasses for plans, decisions, tool results, and vehicle state.
- `tool_registry.py`: tool metadata and schema validation.
- `safety_gateway.py`: local allow/confirm/reject decisions.
- `vehicle_simulator.py`: simulated vehicle state and tool execution.
- `knowledge.py`: deterministic online and manual QA mocks.
- `orchestrator.py`: deterministic MVP intent parser and plan builder.
- `dialogue_runtime.py`: state machine that ties orchestration, gateway, tools, and feedback together.
- `cli.py`: local demo entrypoint.
- `tests/`: unit and end-to-end tests.

## Task 1: Project Skeleton

**Files:**
- Create: `src/car_agent/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/test_models.py`

- [ ] **Step 1: Write the initial import test**

Create `tests/__init__.py`:

```python
"""Test package for the Car Agent MVP."""
```

Create `tests/test_models.py`:

```python
import unittest


class PackageImportTest(unittest.TestCase):
    def test_package_imports(self):
        import car_agent

        self.assertEqual(car_agent.__version__, "0.1.0")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
python -m unittest tests.test_models -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'car_agent'`.

- [ ] **Step 3: Create the package**

Create `src/car_agent/__init__.py`:

```python
"""Car digital-human Agent MVP."""

__version__ = "0.1.0"
```

- [ ] **Step 4: Run test with `PYTHONPATH`**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_models -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/__init__.py tests/__init__.py tests/test_models.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "test: add car agent package skeleton"
```

## Task 2: Shared Domain Models

**Files:**
- Create: `src/car_agent/models.py`
- Modify: `tests/test_models.py`

- [ ] **Step 1: Replace model tests**

Replace `tests/test_models.py`:

```python
import unittest

from car_agent.models import (
    GatewayDecision,
    GatewayDecisionType,
    IntentType,
    RiskLevel,
    ToolPlan,
    ToolResult,
    VehicleState,
)


class DomainModelTest(unittest.TestCase):
    def test_tool_plan_requires_tool_for_vehicle_control(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertTrue(plan.requires_local_gate)

    def test_gateway_decision_supports_confirm(self):
        decision = GatewayDecision(
            decision=GatewayDecisionType.CONFIRM,
            reason_code="DRIVING_CONFIRMATION_REQUIRED",
            message_for_user="当前车辆行驶中，打开车窗需要你再次确认。",
        )

        self.assertEqual(decision.decision, GatewayDecisionType.CONFIRM)

    def test_tool_result_records_state_delta(self):
        result = ToolResult(
            request_id="cmd_001",
            tool="set_hvac_temperature",
            status="success",
            message_for_user="空调已调到 24 度。",
            vehicle_state_delta={"hvac.front.temperature_c": 24},
        )

        self.assertEqual(result.vehicle_state_delta["hvac.front.temperature_c"], 24)

    def test_vehicle_state_defaults_are_safe_for_mvp(self):
        state = VehicleState()

        self.assertEqual(state.speed_kph, 0)
        self.assertEqual(state.gear, "P")
        self.assertTrue(state.driver_present)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_models -v
```

Expected: FAIL because `car_agent.models` does not exist.

- [ ] **Step 3: Implement models**

Create `src/car_agent/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class IntentType(str, Enum):
    VEHICLE_CONTROL = "vehicle_control"
    VEHICLE_QUERY = "vehicle_query"
    ONLINE_QA = "online_qa"
    MANUAL_QA = "manual_qa"
    CHAT = "chat"
    COMPOUND_TASK = "compound_task"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BLOCKED = "blocked"


class GatewayDecisionType(str, Enum):
    ALLOW = "allow"
    CONFIRM = "confirm"
    REJECT = "reject"


class DialogueState(str, Enum):
    IDLE = "idle"
    WAKE_DETECTED = "wake_detected"
    LISTENING = "listening"
    UNDERSTANDING = "understanding"
    PLANNING = "planning"
    AWAITING_CONFIRM = "awaiting_confirm"
    EXECUTING_TOOL = "executing_tool"
    SPEAKING = "speaking"
    INTERRUPTED = "interrupted"
    DEGRADED = "degraded"
    LOCAL_BASIC_INTENT = "local_basic_intent"
    FAILED = "failed"


@dataclass(frozen=True)
class ToolPlan:
    intent: IntentType
    tool: str | None
    args: dict[str, Any] = field(default_factory=dict)
    risk_level: RiskLevel = RiskLevel.LOW
    requires_local_gate: bool = False
    user_confirmation_text: str = ""


@dataclass(frozen=True)
class GatewayDecision:
    decision: GatewayDecisionType
    reason_code: str
    message_for_user: str


@dataclass(frozen=True)
class ToolResult:
    request_id: str
    tool: str
    status: str
    message_for_user: str
    vehicle_state_delta: dict[str, Any] = field(default_factory=dict)
    reason_code: str = ""


@dataclass
class VehicleState:
    speed_kph: int = 0
    gear: str = "P"
    driver_present: bool = True
    network_available: bool = True
    cabin_temperature_c: int = 26
    hvac_temperature_c: int = 26
    hvac_fan_speed: int = 2
    passenger_window_percent: int = 0
    media: str = ""
    navigation_target: str = ""
    tire_pressure_alert: bool = False
    rear_left_tire_kpa: int = 230
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_models -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/models.py tests/test_models.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add shared car agent models"
```

## Task 3: Tool Registry and Schema Validation

**Files:**
- Create: `src/car_agent/tool_registry.py`
- Create: `tests/test_tool_registry.py`

- [ ] **Step 1: Write registry tests**

Create `tests/test_tool_registry.py`:

```python
import unittest

from car_agent.models import RiskLevel
from car_agent.tool_registry import ToolRegistry, ValidationError


class ToolRegistryTest(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry.default()

    def test_known_tool_has_risk_level(self):
        metadata = self.registry.get("open_window")

        self.assertEqual(metadata.risk_level, RiskLevel.MEDIUM)
        self.assertTrue(metadata.requires_local_gate)

    def test_unknown_tool_is_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("start_engine", {})

        self.assertEqual(str(ctx.exception), "UNKNOWN_TOOL")

    def test_open_window_validates_percentage_bounds(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("open_window", {"position": "passenger", "percentage": 101})

        self.assertEqual(str(ctx.exception), "ARG_OUT_OF_RANGE:percentage")

    def test_hvac_temperature_validates_range(self):
        with self.assertRaises(ValidationError) as ctx:
            self.registry.validate("set_hvac_temperature", {"zone": "front", "temperature_c": 5})

        self.assertEqual(str(ctx.exception), "ARG_OUT_OF_RANGE:temperature_c")

    def test_query_vehicle_state_accepts_empty_args(self):
        self.registry.validate("query_vehicle_state", {})


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_tool_registry -v
```

Expected: FAIL because `car_agent.tool_registry` does not exist.

- [ ] **Step 3: Implement registry**

Create `src/car_agent/tool_registry.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from car_agent.models import RiskLevel


class ValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ArgRule:
    kind: type
    required: bool = True
    minimum: int | None = None
    maximum: int | None = None
    enum: tuple[Any, ...] | None = None


@dataclass(frozen=True)
class ToolMetadata:
    name: str
    category: str
    risk_level: RiskLevel
    permission: str
    requires_local_gate: bool
    requires_user_confirm_when_driving: bool
    args: dict[str, ArgRule]


class ToolRegistry:
    def __init__(self, tools: dict[str, ToolMetadata]):
        self._tools = tools

    @classmethod
    def default(cls) -> "ToolRegistry":
        tools = {
            "query_vehicle_state": ToolMetadata(
                name="query_vehicle_state",
                category="vehicle_query",
                risk_level=RiskLevel.LOW,
                permission="vehicle_read",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={},
            ),
            "set_hvac_temperature": ToolMetadata(
                name="set_hvac_temperature",
                category="vehicle_control",
                risk_level=RiskLevel.MEDIUM,
                permission="cabin_control",
                requires_local_gate=True,
                requires_user_confirm_when_driving=False,
                args={
                    "zone": ArgRule(str, enum=("front", "driver", "passenger")),
                    "temperature_c": ArgRule(int, minimum=16, maximum=30),
                },
            ),
            "open_window": ToolMetadata(
                name="open_window",
                category="vehicle_control",
                risk_level=RiskLevel.MEDIUM,
                permission="cabin_control",
                requires_local_gate=True,
                requires_user_confirm_when_driving=True,
                args={
                    "position": ArgRule(str, enum=("driver", "passenger", "rear_left", "rear_right", "all")),
                    "percentage": ArgRule(int, minimum=0, maximum=100),
                },
            ),
            "navigate_to": ToolMetadata(
                name="navigate_to",
                category="vehicle_control",
                risk_level=RiskLevel.MEDIUM,
                permission="navigation",
                requires_local_gate=True,
                requires_user_confirm_when_driving=False,
                args={"target": ArgRule(str)},
            ),
            "play_media": ToolMetadata(
                name="play_media",
                category="vehicle_control",
                risk_level=RiskLevel.MEDIUM,
                permission="media",
                requires_local_gate=True,
                requires_user_confirm_when_driving=False,
                args={"query": ArgRule(str)},
            ),
            "search_weather": ToolMetadata(
                name="search_weather",
                category="online_qa",
                risk_level=RiskLevel.LOW,
                permission="online_search",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={"location": ArgRule(str)},
            ),
            "retrieve_vehicle_manual": ToolMetadata(
                name="retrieve_vehicle_manual",
                category="manual_qa",
                risk_level=RiskLevel.LOW,
                permission="manual_retrieval",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={"query": ArgRule(str)},
            ),
        }
        return cls(tools)

    def get(self, name: str) -> ToolMetadata:
        if name not in self._tools:
            raise ValidationError("UNKNOWN_TOOL")
        return self._tools[name]

    def validate(self, name: str, args: dict[str, Any]) -> None:
        metadata = self.get(name)
        for arg_name, rule in metadata.args.items():
            if rule.required and arg_name not in args:
                raise ValidationError(f"MISSING_ARG:{arg_name}")
            if arg_name not in args:
                continue
            value = args[arg_name]
            if not isinstance(value, rule.kind):
                raise ValidationError(f"ARG_TYPE:{arg_name}")
            if rule.enum is not None and value not in rule.enum:
                raise ValidationError(f"ARG_ENUM:{arg_name}")
            if rule.minimum is not None and value < rule.minimum:
                raise ValidationError(f"ARG_OUT_OF_RANGE:{arg_name}")
            if rule.maximum is not None and value > rule.maximum:
                raise ValidationError(f"ARG_OUT_OF_RANGE:{arg_name}")
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_tool_registry -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/tool_registry.py tests/test_tool_registry.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add tool registry validation"
```

## Task 4: Safety Gateway

**Files:**
- Create: `src/car_agent/safety_gateway.py`
- Create: `tests/test_safety_gateway.py`

- [ ] **Step 1: Write safety gateway tests**

Create `tests/test_safety_gateway.py`:

```python
import unittest

from car_agent.models import GatewayDecisionType, IntentType, RiskLevel, ToolPlan, VehicleState
from car_agent.safety_gateway import SafetyGateway
from car_agent.tool_registry import ToolRegistry


class SafetyGatewayTest(unittest.TestCase):
    def setUp(self):
        self.gateway = SafetyGateway(ToolRegistry.default())

    def test_allows_safe_hvac_command(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState(speed_kph=0))

        self.assertEqual(decision.decision, GatewayDecisionType.ALLOW)

    def test_confirms_window_while_driving(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="open_window",
            args={"position": "passenger", "percentage": 30},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState(speed_kph=40))

        self.assertEqual(decision.decision, GatewayDecisionType.CONFIRM)
        self.assertEqual(decision.reason_code, "DRIVING_CONFIRMATION_REQUIRED")

    def test_rejects_invalid_parameter(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 5},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "ARG_OUT_OF_RANGE:temperature_c")

    def test_rejects_unknown_tool(self):
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="start_engine",
            args={},
            risk_level=RiskLevel.BLOCKED,
            requires_local_gate=True,
        )

        decision = self.gateway.decide(plan, VehicleState())

        self.assertEqual(decision.decision, GatewayDecisionType.REJECT)
        self.assertEqual(decision.reason_code, "UNKNOWN_TOOL")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_safety_gateway -v
```

Expected: FAIL because `car_agent.safety_gateway` does not exist.

- [ ] **Step 3: Implement safety gateway**

Create `src/car_agent/safety_gateway.py`:

```python
from __future__ import annotations

from car_agent.models import GatewayDecision, GatewayDecisionType, RiskLevel, ToolPlan, VehicleState
from car_agent.tool_registry import ToolRegistry, ValidationError


class SafetyGateway:
    def __init__(self, registry: ToolRegistry):
        self._registry = registry

    def decide(self, plan: ToolPlan, vehicle_state: VehicleState, user_confirmed: bool = False) -> GatewayDecision:
        if plan.tool is None:
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code="MISSING_TOOL",
                message_for_user="我没有找到可以执行的车辆能力。",
            )

        try:
            metadata = self._registry.get(plan.tool)
            self._registry.validate(plan.tool, plan.args)
        except ValidationError as exc:
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code=str(exc),
                message_for_user="这个操作的参数不符合车辆安全规则。",
            )

        if metadata.risk_level in (RiskLevel.HIGH, RiskLevel.BLOCKED) or plan.risk_level in (RiskLevel.HIGH, RiskLevel.BLOCKED):
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code="RISK_LEVEL_BLOCKED",
                message_for_user="这个车辆操作当前不开放语音控制。",
            )

        if metadata.requires_user_confirm_when_driving and vehicle_state.speed_kph > 0 and not user_confirmed:
            return GatewayDecision(
                decision=GatewayDecisionType.CONFIRM,
                reason_code="DRIVING_CONFIRMATION_REQUIRED",
                message_for_user="当前车辆行驶中，执行这个操作需要你再次确认。",
            )

        if not vehicle_state.driver_present:
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code="DRIVER_NOT_PRESENT",
                message_for_user="未检测到驾驶员，不能执行这个车辆操作。",
            )

        return GatewayDecision(
            decision=GatewayDecisionType.ALLOW,
            reason_code="ALLOWED",
            message_for_user="安全校验通过。",
        )
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_safety_gateway -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/safety_gateway.py tests/test_safety_gateway.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add local safety gateway"
```

## Task 5: Vehicle Simulator

**Files:**
- Create: `src/car_agent/vehicle_simulator.py`
- Create: `tests/test_vehicle_simulator.py`

- [ ] **Step 1: Write simulator tests**

Create `tests/test_vehicle_simulator.py`:

```python
import unittest

from car_agent.models import ToolPlan, IntentType, RiskLevel, VehicleState
from car_agent.vehicle_simulator import VehicleSimulator


class VehicleSimulatorTest(unittest.TestCase):
    def test_sets_hvac_temperature(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="set_hvac_temperature",
            args={"zone": "front", "temperature_c": 24},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_001", plan)

        self.assertEqual(result.status, "success")
        self.assertEqual(simulator.state.hvac_temperature_c, 24)

    def test_opens_passenger_window(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="open_window",
            args={"position": "passenger", "percentage": 30},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_002", plan)

        self.assertEqual(result.vehicle_state_delta["windows.passenger.percent"], 30)

    def test_unknown_execution_returns_failure(self):
        simulator = VehicleSimulator(VehicleState())
        plan = ToolPlan(
            intent=IntentType.VEHICLE_CONTROL,
            tool="unknown_tool",
            args={},
            risk_level=RiskLevel.MEDIUM,
            requires_local_gate=True,
        )

        result = simulator.execute("cmd_003", plan)

        self.assertEqual(result.status, "failed")
        self.assertEqual(result.reason_code, "UNKNOWN_EXECUTOR")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_vehicle_simulator -v
```

Expected: FAIL because `car_agent.vehicle_simulator` does not exist.

- [ ] **Step 3: Implement simulator**

Create `src/car_agent/vehicle_simulator.py`:

```python
from __future__ import annotations

from car_agent.models import ToolPlan, ToolResult, VehicleState


class VehicleSimulator:
    def __init__(self, state: VehicleState | None = None):
        self.state = state or VehicleState()

    def execute(self, request_id: str, plan: ToolPlan) -> ToolResult:
        if plan.tool == "set_hvac_temperature":
            value = int(plan.args["temperature_c"])
            self.state.hvac_temperature_c = value
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={"hvac.front.temperature_c": value},
                message_for_user=f"空调已调到 {value} 度。",
            )

        if plan.tool == "open_window":
            percentage = int(plan.args["percentage"])
            position = str(plan.args["position"])
            if position == "passenger":
                self.state.passenger_window_percent = percentage
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={f"windows.{position}.percent": percentage},
                message_for_user=f"{position} 车窗已打开到 {percentage}%。",
            )

        if plan.tool == "navigate_to":
            target = str(plan.args["target"])
            self.state.navigation_target = target
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={"navigation.target": target},
                message_for_user=f"已为你导航到{target}。",
            )

        if plan.tool == "play_media":
            query = str(plan.args["query"])
            self.state.media = query
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={"media.query": query},
                message_for_user=f"开始播放{query}。",
            )

        return ToolResult(
            request_id=request_id,
            tool=plan.tool or "",
            status="failed",
            reason_code="UNKNOWN_EXECUTOR",
            message_for_user="这个车辆能力还没有接入执行器。",
        )
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_vehicle_simulator -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/vehicle_simulator.py tests/test_vehicle_simulator.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add vehicle simulator"
```

## Task 6: Knowledge Services

**Files:**
- Create: `src/car_agent/knowledge.py`
- Create: `tests/test_knowledge.py`

- [ ] **Step 1: Write knowledge tests**

Create `tests/test_knowledge.py`:

```python
import unittest

from car_agent.knowledge import KnowledgeService


class KnowledgeServiceTest(unittest.TestCase):
    def setUp(self):
        self.service = KnowledgeService()

    def test_weather_answer_is_short(self):
        answer = self.service.search_weather("目的地")

        self.assertIn("目的地", answer)
        self.assertLessEqual(len(answer), 80)

    def test_charging_station_answer_mentions_distance(self):
        answer = self.service.search_charging_stations()

        self.assertIn("2.3 公里", answer)
        self.assertIn("空闲桩", answer)

    def test_manual_answer_for_tire_pressure(self):
        answer = self.service.retrieve_vehicle_manual("胎压报警是什么意思")

        self.assertIn("胎压", answer)
        self.assertIn("车主手册", answer)

    def test_manual_unknown_answer_is_honest(self):
        answer = self.service.retrieve_vehicle_manual("飞行模式怎么打开")

        self.assertIn("没有在当前车辆资料中找到", answer)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_knowledge -v
```

Expected: FAIL because `car_agent.knowledge` does not exist.

- [ ] **Step 3: Implement knowledge service**

Create `src/car_agent/knowledge.py`:

```python
from __future__ import annotations


class KnowledgeService:
    def search_weather(self, location: str) -> str:
        return f"{location}今天多云，气温 22 到 28 度，适合正常出行。"

    def search_charging_stations(self) -> str:
        return "最近的可用快充站在 2.3 公里外，当前有 4 个空闲桩，我可以帮你导航过去。"

    def retrieve_vehicle_manual(self, query: str) -> str:
        if "胎压" in query or "报警" in query:
            return "根据车主手册，胎压报警通常表示某个轮胎胎压异常，建议降低车速并尽快检查轮胎。"
        if "空调" in query:
            return "根据车主手册，空调温度可在 16 到 30 度之间调节。"
        return "没有在当前车辆资料中找到可靠答案，建议查看车主手册或联系售后。"
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_knowledge -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/knowledge.py tests/test_knowledge.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add mock knowledge services"
```

## Task 7: Orchestrator

**Files:**
- Create: `src/car_agent/orchestrator.py`
- Create: `tests/test_orchestrator.py`

- [ ] **Step 1: Write orchestrator tests**

Create `tests/test_orchestrator.py`:

```python
import unittest

from car_agent.models import IntentType
from car_agent.orchestrator import Orchestrator


class OrchestratorTest(unittest.TestCase):
    def setUp(self):
        self.orchestrator = Orchestrator()

    def test_parses_hvac_command(self):
        plan = self.orchestrator.plan("把空调调到 24 度")

        self.assertEqual(plan.intent, IntentType.VEHICLE_CONTROL)
        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(plan.args["temperature_c"], 24)

    def test_parses_cold_comfort_command(self):
        plan = self.orchestrator.plan("我有点冷")

        self.assertEqual(plan.tool, "set_hvac_temperature")
        self.assertEqual(plan.args["temperature_c"], 25)

    def test_parses_window_command(self):
        plan = self.orchestrator.plan("打开副驾车窗一点")

        self.assertEqual(plan.tool, "open_window")
        self.assertEqual(plan.args["position"], "passenger")
        self.assertEqual(plan.args["percentage"], 30)

    def test_parses_manual_question(self):
        plan = self.orchestrator.plan("胎压报警是什么意思")

        self.assertEqual(plan.intent, IntentType.MANUAL_QA)
        self.assertEqual(plan.tool, "retrieve_vehicle_manual")

    def test_parses_weather_question(self):
        plan = self.orchestrator.plan("今天目的地天气怎么样")

        self.assertEqual(plan.intent, IntentType.ONLINE_QA)
        self.assertEqual(plan.tool, "search_weather")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_orchestrator -v
```

Expected: FAIL because `car_agent.orchestrator` does not exist.

- [ ] **Step 3: Implement orchestrator**

Create `src/car_agent/orchestrator.py`:

```python
from __future__ import annotations

import re

from car_agent.models import IntentType, RiskLevel, ToolPlan


class Orchestrator:
    def plan(self, user_text: str) -> ToolPlan:
        text = user_text.strip()

        hvac_match = re.search(r"空调.*?(\d{2})\s*度", text)
        if hvac_match:
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="set_hvac_temperature",
                args={"zone": "front", "temperature_c": int(hvac_match.group(1))},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text=f"我来把空调调到 {hvac_match.group(1)} 度。",
            )

        if "冷" in text:
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="set_hvac_temperature",
                args={"zone": "front", "temperature_c": 25},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text="我来把空调调暖一点。",
            )

        if "车窗" in text and ("打开" in text or "开" in text):
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="open_window",
                args={"position": "passenger", "percentage": 30},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text="我来打开副驾车窗一点。",
            )

        if "充电站" in text:
            return ToolPlan(
                intent=IntentType.ONLINE_QA,
                tool="search_charging_stations",
                args={},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        if "天气" in text:
            return ToolPlan(
                intent=IntentType.ONLINE_QA,
                tool="search_weather",
                args={"location": "目的地"},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        if "胎压" in text or "报警" in text:
            return ToolPlan(
                intent=IntentType.MANUAL_QA,
                tool="retrieve_vehicle_manual",
                args={"query": text},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        if "音乐" in text or "轻音乐" in text:
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="play_media",
                args={"query": "轻音乐"},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
            )

        return ToolPlan(
            intent=IntentType.CHAT,
            tool=None,
            args={"text": text},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_orchestrator -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/orchestrator.py tests/test_orchestrator.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add MVP orchestrator"
```

## Task 8: Dialogue Runtime

**Files:**
- Create: `src/car_agent/dialogue_runtime.py`
- Create: `tests/test_dialogue_runtime.py`

- [ ] **Step 1: Write runtime tests**

Create `tests/test_dialogue_runtime.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_dialogue_runtime -v
```

Expected: FAIL because `car_agent.dialogue_runtime` does not exist.

- [ ] **Step 3: Implement runtime**

Create `src/car_agent/dialogue_runtime.py`:

```python
from __future__ import annotations

from car_agent.knowledge import KnowledgeService
from car_agent.models import DialogueState, GatewayDecisionType, IntentType, VehicleState
from car_agent.orchestrator import Orchestrator
from car_agent.safety_gateway import SafetyGateway
from car_agent.tool_registry import ToolRegistry
from car_agent.vehicle_simulator import VehicleSimulator


class DialogueRuntime:
    def __init__(self, vehicle_state: VehicleState | None = None):
        self.state = DialogueState.IDLE
        self.registry = ToolRegistry.default()
        self.gateway = SafetyGateway(self.registry)
        self.vehicle = VehicleSimulator(vehicle_state or VehicleState())
        self.knowledge = KnowledgeService()
        self.orchestrator = Orchestrator()
        self._counter = 0

    def handle(self, user_text: str, user_confirmed: bool = False) -> str:
        self.state = DialogueState.UNDERSTANDING
        plan = self.orchestrator.plan(user_text)

        self.state = DialogueState.PLANNING

        if plan.intent == IntentType.CHAT:
            self.state = DialogueState.SPEAKING
            self.state = DialogueState.IDLE
            return "我在，这个问题我可以陪你聊。"

        if plan.tool == "search_weather":
            self.state = DialogueState.SPEAKING
            answer = self.knowledge.search_weather(str(plan.args["location"]))
            self.state = DialogueState.IDLE
            return answer

        if plan.tool == "search_charging_stations":
            self.state = DialogueState.SPEAKING
            answer = self.knowledge.search_charging_stations()
            self.state = DialogueState.IDLE
            return answer

        if plan.tool == "retrieve_vehicle_manual":
            self.state = DialogueState.SPEAKING
            answer = self.knowledge.retrieve_vehicle_manual(str(plan.args["query"]))
            self.state = DialogueState.IDLE
            return answer

        decision = self.gateway.decide(plan, self.vehicle.state, user_confirmed=user_confirmed)
        if decision.decision == GatewayDecisionType.CONFIRM:
            self.state = DialogueState.AWAITING_CONFIRM
            return decision.message_for_user
        if decision.decision == GatewayDecisionType.REJECT:
            self.state = DialogueState.FAILED
            return decision.message_for_user

        self.state = DialogueState.EXECUTING_TOOL
        self._counter += 1
        result = self.vehicle.execute(f"cmd_{self._counter:03d}", plan)

        self.state = DialogueState.SPEAKING
        message = result.message_for_user
        self.state = DialogueState.IDLE
        return message
```

- [ ] **Step 4: Run tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_dialogue_runtime -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/dialogue_runtime.py tests/test_dialogue_runtime.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add dialogue runtime"
```

## Task 9: End-to-End Tests and CLI

**Files:**
- Create: `src/car_agent/cli.py`
- Create: `tests/test_e2e.py`

- [ ] **Step 1: Write end-to-end tests**

Create `tests/test_e2e.py`:

```python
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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify CLI is still missing**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest tests.test_e2e -v
```

Expected: PASS for runtime behavior. CLI is added in the next step because the E2E test validates the runtime, not shell I/O.

- [ ] **Step 3: Add CLI**

Create `src/car_agent/cli.py`:

```python
from __future__ import annotations

from car_agent.dialogue_runtime import DialogueRuntime


def main() -> None:
    runtime = DialogueRuntime()
    print("Car Agent MVP. 输入 exit 退出。")
    while True:
        user_text = input("你: ").strip()
        if user_text.lower() in {"exit", "quit"}:
            print("数字人: 再见。")
            return
        if not user_text:
            continue
        print(f"数字人: {runtime.handle(user_text)}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run all tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest discover -s tests -v
```

Expected: PASS.

- [ ] **Step 5: Smoke test CLI**

Run:

```bash
$env:PYTHONPATH="src"; python -m car_agent.cli
```

Manual input:

```text
把空调调到 24 度
exit
```

Expected output includes:

```text
数字人: 空调已调到 24 度。
数字人: 再见。
```

- [ ] **Step 6: Commit**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/cli.py tests/test_e2e.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add car agent MVP e2e flow"
```

## Task 10: Documentation and Final Verification

**Files:**
- Create: `README.md`

- [ ] **Step 1: Add README**

Create `README.md`:

```markdown
# CarAgent

车载智能对话数字人 Agent MVP。

## 当前目标

本项目先实现一个本地可运行的 MVP 垂直切片：

- 文本输入模拟语音入口
- 规则型 Agent 模拟云端编排
- 本地安全网关裁决控车命令
- 车辆能力模拟器执行工具
- Mock 联网问答和车辆知识问答
- 对话运行时输出数字人播报文案

## 运行测试

```powershell
$env:PYTHONPATH="src"; python -m unittest discover -s tests -v
```

## 运行 Demo

```powershell
$env:PYTHONPATH="src"; python -m car_agent.cli
```

可输入：

```text
把空调调到 24 度
打开副驾车窗一点
今天目的地天气怎么样
胎压报警是什么意思
放点轻音乐
```

## 设计文档

- `docs/superpowers/specs/2026-06-16-car-agent-design.md`
- `docs/superpowers/plans/2026-06-16-car-agent-mvp.md`
```

- [ ] **Step 2: Run all tests**

Run:

```bash
$env:PYTHONPATH="src"; python -m unittest discover -s tests -v
```

Expected: all tests PASS.

- [ ] **Step 3: Check working tree**

Run:

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent status --short
```

Expected before commit: `?? README.md`.

- [ ] **Step 4: Commit README**

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent add README.md
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "docs: add MVP usage guide"
```

- [ ] **Step 5: Final local verification**

Run:

```bash
git -c safe.directory=D:/data/pycharmproject/CarAgent log --oneline -5
git -c safe.directory=D:/data/pycharmproject/CarAgent status --short
```

Expected:

```text
status --short
```

prints no changed files.

## Self-Review

Spec coverage:

- MVP scope maps to Tasks 1, 8, 9, and 10.
- Module boundaries map to Tasks 2 through 8.
- Agent orchestration maps to Task 7.
- Tool schema and execution map to Tasks 3 and 5.
- Safety gateway maps to Task 4.
- RAG and online question answering map to Task 6.
- State machine and digital-human feedback map to Task 8.
- Testing and acceptance map to Tasks 1 through 10.

Placeholder scan:

- The plan contains no unfinished placeholder markers or unspecified file paths.
- Every code-producing task includes exact file paths and complete code.

Type consistency:

- `ToolPlan`, `GatewayDecision`, `ToolResult`, `VehicleState`, `IntentType`, `RiskLevel`, `DialogueState`, and `GatewayDecisionType` are defined in Task 2 and reused consistently.
- Tool names in the orchestrator, registry, simulator, and tests match: `set_hvac_temperature`, `open_window`, `navigate_to`, `play_media`, `search_weather`, `search_charging_stations`, and `retrieve_vehicle_manual`.

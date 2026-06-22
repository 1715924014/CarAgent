# Intelligent Interaction Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a user-need and response-strategy layer so broad in-car requests are answered, clarified, suggested, or executed appropriately instead of being forced into a single tool call.

**Architecture:** Introduce small focused interaction models plus deterministic rule-based need analysis/action planning. The LangGraph runtime will run need analysis before existing tool validation and keep all vehicle-control execution behind `ToolRegistry` and `SafetyGateway`.

**Tech Stack:** Python dataclasses/enums, LangGraph, FastAPI/Pydantic, unittest, existing static dashboard JavaScript.

---

## File Structure

- Create `src/car_agent/interaction.py`: `UserNeed`, `ResponseStrategyType`, `PendingSuggestion`, `InteractionDecision`, rule-based `NeedAnalyzer`, and `ActionPlanner`.
- Modify `src/car_agent/models.py`: add no broad refactor; only import-safe support types if needed.
- Modify `src/car_agent/tool_registry.py`: register non-mutating information tools `plan_trip`, `recommend_destination`, `recommend_comfort_action`.
- Modify `src/car_agent/knowledge.py`: add deterministic trip, destination, and comfort recommendation responses.
- Modify `src/car_agent/graph_state.py`: include `user_need`, `interaction_decision`, and `pending_suggestion`.
- Modify `src/car_agent/graph_runtime.py`: add interaction nodes, keep existing safety execution path, store/clear pending suggestions.
- Modify `src/car_agent/planner.py`: strengthen LLM prompt so planning/comfort/recommendation requests use information tools rather than direct vehicle mutation.
- Modify `src/car_agent/api.py`: expose `need_category`, `response_strategy`, and `pending_suggestion`.
- Modify `src/car_agent/static/app.js`: show need/strategy diagnostics in the dashboard.
- Test files:
  - Create `tests/test_interaction.py`
  - Modify `tests/test_graph_runtime.py`
  - Modify `tests/test_api.py`
  - Modify `tests/test_planner.py`

---

### Task 1: Interaction Models And Rule-Based Need Analysis

**Files:**
- Create: `src/car_agent/interaction.py`
- Test: `tests/test_interaction.py`

- [ ] **Step 1: Write failing tests for need analysis**

Create `tests/test_interaction.py`:

```python
import unittest

from car_agent.interaction import (
    NeedAnalyzer,
    NeedCategory,
    ResponseStrategyType,
    RuleBasedActionPlanner,
)
from car_agent.models import VehicleState


class InteractionTest(unittest.TestCase):
    def setUp(self):
        self.analyzer = NeedAnalyzer()
        self.planner = RuleBasedActionPlanner()

    def test_classifies_trip_planning(self):
        need = self.analyzer.analyze("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(need.category, NeedCategory.TRIP_PLANNING)
        self.assertEqual(need.slots["destination"], "大理")
        self.assertFalse(need.needs_clarification)

    def test_classifies_direct_navigation(self):
        need = self.analyzer.analyze("导航到大理")

        self.assertEqual(need.category, NeedCategory.DIRECT_CONTROL)
        self.assertEqual(need.slots["destination"], "大理")

    def test_classifies_comfort_and_fatigue(self):
        comfort = self.analyzer.analyze("车里有点闷")
        fatigue = self.analyzer.analyze("我有点困，帮我提提神")

        self.assertEqual(comfort.category, NeedCategory.COMFORT)
        self.assertEqual(comfort.slots["symptom"], "stuffy")
        self.assertEqual(fatigue.category, NeedCategory.COMFORT)
        self.assertEqual(fatigue.slots["symptom"], "fatigue")

    def test_trip_planning_creates_advice_and_pending_navigation_suggestion(self):
        need = self.analyzer.analyze("我想要去大理游玩，帮我规划一下路线")
        decision = self.planner.decide(need, VehicleState())

        self.assertEqual(decision.strategy, ResponseStrategyType.SUGGEST_THEN_OFFER_ACTION)
        self.assertEqual(decision.info_tool, "plan_trip")
        self.assertEqual(decision.info_args["destination"], "大理")
        self.assertIsNotNone(decision.pending_suggestion)
        self.assertEqual(decision.pending_suggestion.tool, "navigate_to")
        self.assertEqual(decision.pending_suggestion.args["target"], "大理")

    def test_comfort_request_suggests_without_vehicle_mutation_plan(self):
        need = self.analyzer.analyze("车里有点闷")
        decision = self.planner.decide(need, VehicleState())

        self.assertEqual(decision.strategy, ResponseStrategyType.SUGGEST_THEN_OFFER_ACTION)
        self.assertEqual(decision.info_tool, "recommend_comfort_action")
        self.assertIsNotNone(decision.pending_suggestion)
        self.assertEqual(decision.pending_suggestion.tool, "open_window")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_interaction -v
```

Expected: fail with `ModuleNotFoundError: No module named 'car_agent.interaction'`.

- [ ] **Step 3: Implement interaction models and deterministic analyzer**

Create `src/car_agent/interaction.py`:

```python
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from car_agent.models import RiskLevel, ToolPlan, VehicleState


class NeedCategory(str, Enum):
    DIRECT_CONTROL = "direct_control"
    VEHICLE_QUERY = "vehicle_query"
    INFORMATION = "information"
    TRIP_PLANNING = "trip_planning"
    COMFORT = "comfort"
    RECOMMENDATION = "recommendation"
    MULTI_STEP = "multi_step"
    CHAT = "chat"
    AMBIGUOUS = "ambiguous"


class ConfidenceLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ResponseStrategyType(str, Enum):
    ANSWER_ONLY = "answer_only"
    ASK_CLARIFICATION = "ask_clarification"
    SUGGEST_THEN_OFFER_ACTION = "suggest_then_offer_action"
    EXECUTE_TOOL = "execute_tool"
    COMPOUND = "compound"


@dataclass(frozen=True)
class UserNeed:
    category: NeedCategory
    summary: str
    slots: dict[str, Any] = field(default_factory=dict)
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    needs_clarification: bool = False
    clarification_question: str = ""


@dataclass(frozen=True)
class PendingSuggestion:
    kind: str
    tool: str
    args: dict[str, Any]
    message: str


@dataclass(frozen=True)
class InteractionDecision:
    strategy: ResponseStrategyType
    message: str = ""
    info_tool: str | None = None
    info_args: dict[str, Any] = field(default_factory=dict)
    tool_plan: ToolPlan | None = None
    pending_suggestion: PendingSuggestion | None = None


class NeedAnalyzer:
    def analyze(self, user_text: str) -> UserNeed:
        text = user_text.strip()
        destination = _extract_destination(text)

        if _is_trip_planning(text):
            return UserNeed(
                category=NeedCategory.TRIP_PLANNING,
                summary="用户想要出行路线和游玩规划",
                slots={"destination": destination or "目的地"},
                confidence=ConfidenceLevel.HIGH if destination else ConfidenceLevel.MEDIUM,
                needs_clarification=not bool(destination),
                clarification_question="你想去哪个城市或景点？",
            )

        if _is_direct_navigation(text):
            return UserNeed(
                category=NeedCategory.DIRECT_CONTROL,
                summary="用户想要直接导航",
                slots={"destination": destination or text},
                confidence=ConfidenceLevel.HIGH,
            )

        if "闷" in text or "通风" in text:
            return UserNeed(
                category=NeedCategory.COMFORT,
                summary="用户觉得车内空气不够舒适",
                slots={"symptom": "stuffy"},
                confidence=ConfidenceLevel.HIGH,
            )

        if "困" in text or "犯困" in text or "提神" in text:
            return UserNeed(
                category=NeedCategory.COMFORT,
                summary="用户有疲劳或提神需求",
                slots={"symptom": "fatigue"},
                confidence=ConfidenceLevel.HIGH,
            )

        if "推荐" in text and ("玩" in text or "去哪" in text or "周末" in text):
            return UserNeed(
                category=NeedCategory.RECOMMENDATION,
                summary="用户想要目的地推荐",
                slots={"preference": text},
                confidence=ConfidenceLevel.MEDIUM,
            )

        return UserNeed(
            category=NeedCategory.CHAT,
            summary="普通对话或未识别需求",
            slots={},
            confidence=ConfidenceLevel.LOW,
        )


class RuleBasedActionPlanner:
    def decide(
        self,
        need: UserNeed,
        vehicle_state: VehicleState,
        pending_suggestion: PendingSuggestion | None = None,
    ) -> InteractionDecision:
        if need.needs_clarification:
            return InteractionDecision(
                strategy=ResponseStrategyType.ASK_CLARIFICATION,
                message=need.clarification_question,
            )

        if need.category == NeedCategory.TRIP_PLANNING:
            destination = str(need.slots.get("destination", "目的地"))
            return InteractionDecision(
                strategy=ResponseStrategyType.SUGGEST_THEN_OFFER_ACTION,
                info_tool="plan_trip",
                info_args={"destination": destination},
                pending_suggestion=PendingSuggestion(
                    kind="navigation",
                    tool="navigate_to",
                    args={"target": destination},
                    message=f"要不要现在开始导航到{destination}？",
                ),
            )

        if need.category == NeedCategory.COMFORT:
            symptom = str(need.slots.get("symptom", "comfort"))
            suggestion = None
            if symptom == "stuffy":
                suggestion = PendingSuggestion(
                    kind="comfort",
                    tool="open_window",
                    args={"position": "passenger", "percentage": 20},
                    message="要不要我帮你打开一点副驾车窗通风？",
                )
            return InteractionDecision(
                strategy=ResponseStrategyType.SUGGEST_THEN_OFFER_ACTION,
                info_tool="recommend_comfort_action",
                info_args={"symptom": symptom},
                pending_suggestion=suggestion,
            )

        if need.category == NeedCategory.RECOMMENDATION:
            return InteractionDecision(
                strategy=ResponseStrategyType.ANSWER_ONLY,
                info_tool="recommend_destination",
                info_args={"preference": str(need.slots.get("preference", ""))},
            )

        return InteractionDecision(strategy=ResponseStrategyType.EXECUTE_TOOL)


def accepts_pending_suggestion(user_text: str) -> bool:
    text = user_text.strip()
    return any(token in text for token in ("开始导航", "确认导航", "导航过去", "就按这个", "确认", "可以"))


def _is_trip_planning(text: str) -> bool:
    planning_words = ("规划", "安排", "路线", "游玩", "行程", "沿途", "怎么玩")
    direct_words = ("导航到", "带我去", "开始导航")
    return any(word in text for word in planning_words) and not any(word in text for word in direct_words)


def _is_direct_navigation(text: str) -> bool:
    return any(word in text for word in ("导航到", "带我去", "开始导航到"))


def _extract_destination(text: str) -> str:
    patterns = [
        r"去(?P<dest>[\u4e00-\u9fa5A-Za-z0-9·]{2,12})(?:游玩|玩|旅行|旅游|，|,|。|$)",
        r"导航到(?P<dest>[\u4e00-\u9fa5A-Za-z0-9·]{2,12})",
        r"带我去(?P<dest>[\u4e00-\u9fa5A-Za-z0-9·]{2,12})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group("dest").strip()
    return ""
```

- [ ] **Step 4: Run tests to verify they pass**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_interaction -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/interaction.py tests/test_interaction.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add interaction need analysis"
```

---

### Task 2: Non-Mutating Information Tools

**Files:**
- Modify: `src/car_agent/tool_registry.py`
- Modify: `src/car_agent/knowledge.py`
- Test: `tests/test_tool_registry.py`
- Test: `tests/test_knowledge.py`

- [ ] **Step 1: Write failing tests for information tools**

Append to `tests/test_tool_registry.py`:

```python
    def test_plan_trip_requires_destination(self):
        registry = ToolRegistry.default()

        registry.validate("plan_trip", {"destination": "大理"})

        with self.assertRaises(ValidationError):
            registry.validate("plan_trip", {})

    def test_comfort_recommendation_accepts_symptom(self):
        registry = ToolRegistry.default()

        registry.validate("recommend_comfort_action", {"symptom": "stuffy"})
```

Append to `tests/test_knowledge.py`:

```python
    def test_plan_trip_returns_advice_and_navigation_offer(self):
        service = KnowledgeService()

        message = service.plan_trip("大理")

        self.assertIn("大理", message)
        self.assertIn("路线", message)
        self.assertIn("导航", message)

    def test_recommend_comfort_action_for_fatigue(self):
        service = KnowledgeService()

        message = service.recommend_comfort_action("fatigue")

        self.assertIn("休息", message)
        self.assertIn("安全", message)
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_tool_registry tests.test_knowledge -v
```

Expected: fail because `plan_trip` and recommendation methods do not exist.

- [ ] **Step 3: Register tools and add knowledge responses**

In `src/car_agent/tool_registry.py`, add metadata entries:

```python
            "plan_trip": ToolMetadata(
                name="plan_trip",
                required_args={"destination": str},
                optional_args={"origin": str, "preferences": str},
                risk_level=RiskLevel.LOW,
                permission="network",
                category="online_qa",
            ),
            "recommend_destination": ToolMetadata(
                name="recommend_destination",
                required_args={},
                optional_args={"preference": str},
                risk_level=RiskLevel.LOW,
                permission="network",
                category="online_qa",
            ),
            "recommend_comfort_action": ToolMetadata(
                name="recommend_comfort_action",
                required_args={"symptom": str},
                optional_args={},
                risk_level=RiskLevel.LOW,
                permission="local_advice",
                category="manual_qa",
            ),
```

In `src/car_agent/knowledge.py`, add:

```python
    def plan_trip(self, destination: str) -> str:
        return (
            f"可以，我先按自驾出行帮你规划到{destination}的思路：优先选择主干高速路线，"
            "出发前确认电量或油量，途中每 2 小时安排一次休息；到达后可以先去核心景区，"
            "再根据时间安排周边轻松游玩。要不要我现在为你开始导航？"
        )

    def recommend_destination(self, preference: str) -> str:
        if "周末" in preference:
            return "周末更适合选择 1 到 2 小时车程内的目的地，优先考虑停车方便、返程压力小的景区。"
        return "我建议先确定出发城市、可用时间和偏好，我可以再帮你筛选适合的目的地。"

    def recommend_comfort_action(self, symptom: str) -> str:
        if symptom == "stuffy":
            return "车里有点闷的话，可以先提高风量或打开一点副驾车窗通风。要不要我帮你打开一点副驾车窗？"
        if symptom == "fatigue":
            return "如果你有点困，安全优先，建议尽快到服务区或安全地点休息，也可以先开窗通风、播放轻快音乐。"
        return "我可以帮你调整空调、通风或播放舒缓音乐，你想先改善哪一项？"
```

- [ ] **Step 4: Run tests to verify they pass**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_tool_registry tests.test_knowledge -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/tool_registry.py src/car_agent/knowledge.py tests/test_tool_registry.py tests/test_knowledge.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: add advisory information tools"
```

---

### Task 3: LangGraph Runtime Integration

**Files:**
- Modify: `src/car_agent/graph_state.py`
- Modify: `src/car_agent/graph_runtime.py`
- Test: `tests/test_graph_runtime.py`
- Test: `tests/test_dialogue_runtime.py`

- [ ] **Step 1: Write failing runtime tests**

Append to `tests/test_graph_runtime.py`:

```python
    def test_trip_planning_answers_without_navigation_mutation(self):
        runtime = CarAgentGraphRuntime()

        result = runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(result.dialogue_state, DialogueState.IDLE)
        self.assertIn("大理", result.message)
        self.assertIn("导航", result.message)
        self.assertEqual(runtime.vehicle.state.navigation_target, "")
        self.assertEqual(result.need_category, "trip_planning")
        self.assertEqual(result.response_strategy, "suggest_then_offer_action")
        self.assertTrue(result.pending_suggestion)

    def test_trip_planning_follow_up_starts_navigation(self):
        runtime = CarAgentGraphRuntime()
        runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        result = runtime.invoke("开始导航")

        self.assertEqual(result.dialogue_state, DialogueState.IDLE)
        self.assertEqual(runtime.vehicle.state.navigation_target, "大理")
        self.assertEqual(result.response_strategy, "execute_tool")

    def test_unrelated_command_clears_pending_suggestion(self):
        runtime = CarAgentGraphRuntime()
        runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        result = runtime.invoke("把空调调到 24 度")

        self.assertEqual(runtime.vehicle.state.hvac_temperature_c, 24)
        self.assertEqual(runtime.vehicle.state.navigation_target, "")
        self.assertFalse(result.pending_suggestion)

    def test_stuffy_comfort_request_suggests_without_opening_window(self):
        runtime = CarAgentGraphRuntime()

        result = runtime.invoke("车里有点闷")

        self.assertIn("通风", result.message)
        self.assertEqual(runtime.vehicle.state.passenger_window_percent, 0)
        self.assertEqual(result.need_category, "comfort")
        self.assertEqual(result.response_strategy, "suggest_then_offer_action")
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_graph_runtime -v
```

Expected: fail because `GraphRunResult` does not expose need diagnostics and runtime does not handle suggestions.

- [ ] **Step 3: Extend state and runtime**

In `src/car_agent/graph_state.py`, add optional fields:

```python
    user_need: UserNeed | None
    interaction_decision: InteractionDecision | None
    pending_suggestion: PendingSuggestion | None
```

In `src/car_agent/graph_runtime.py`:

- Import interaction types:

```python
from car_agent.interaction import (
    InteractionDecision,
    NeedAnalyzer,
    PendingSuggestion,
    ResponseStrategyType,
    RuleBasedActionPlanner,
    accepts_pending_suggestion,
)
```

- Add fields to `GraphRunResult`:

```python
    need_category: str
    response_strategy: str
    pending_suggestion: bool
```

- Add runtime members in `__init__`:

```python
        self.need_analyzer = NeedAnalyzer()
        self.action_planner = RuleBasedActionPlanner()
        self._pending_suggestion: PendingSuggestion | None = None
```

- Add new graph nodes before validation:

```python
        graph.add_node("analyze_need", self._analyze_need)
        graph.add_node("choose_strategy", self._choose_strategy)
        graph.add_node("generate_response_or_plan", self._generate_response_or_plan)
```

- Route:

```python
        graph.add_edge("normalize_input", "analyze_need")
        graph.add_edge("analyze_need", "choose_strategy")
        graph.add_edge("choose_strategy", "generate_response_or_plan")
        graph.add_edge("generate_response_or_plan", "plan_intent")
```

- Implement:

```python
    def _analyze_need(self, state: CarAgentGraphState) -> CarAgentGraphState:
        text = state.get("normalized_text", "")
        if self._pending_suggestion and accepts_pending_suggestion(text):
            return {
                "user_need": None,
                "interaction_decision": InteractionDecision(
                    strategy=ResponseStrategyType.EXECUTE_TOOL,
                    tool_plan=ToolPlan(
                        intent=IntentType.VEHICLE_CONTROL,
                        tool=self._pending_suggestion.tool,
                        args=self._pending_suggestion.args,
                        risk_level=RiskLevel.MEDIUM,
                        requires_local_gate=True,
                    ),
                ),
            }
        return {"user_need": self.need_analyzer.analyze(text)}

    def _choose_strategy(self, state: CarAgentGraphState) -> CarAgentGraphState:
        if state.get("interaction_decision") is not None:
            return {}
        need = state["user_need"]
        decision = self.action_planner.decide(need, self.vehicle.state, self._pending_suggestion)
        return {"interaction_decision": decision}

    def _generate_response_or_plan(self, state: CarAgentGraphState) -> CarAgentGraphState:
        decision = state["interaction_decision"]
        if decision.strategy == ResponseStrategyType.EXECUTE_TOOL:
            if decision.tool_plan is not None:
                self._pending_suggestion = None
                return {"plan": decision.tool_plan, "skip_planner": True}
            self._pending_suggestion = None
            return {}
        if decision.strategy == ResponseStrategyType.ASK_CLARIFICATION:
            self._pending_suggestion = None
            return {
                "route": "final",
                "message": decision.message,
                "dialogue_state": DialogueState.IDLE,
            }
        if decision.info_tool:
            self._pending_suggestion = decision.pending_suggestion
            return {
                "plan": ToolPlan(
                    intent=IntentType.ONLINE_QA,
                    tool=decision.info_tool,
                    args=decision.info_args,
                    risk_level=RiskLevel.LOW,
                    requires_local_gate=False,
                ),
                "skip_planner": True,
            }
        return {}
```

- Update `_plan_intent` to honor `skip_planner`:

```python
        if state.get("skip_planner") and state.get("plan") is not None:
            plan = state["plan"]
        elif state.get("user_confirmed") and pending_plan is not None:
            plan = pending_plan
        else:
            ...
```

- Update `_answer_information` to call new knowledge methods for `plan_trip`, `recommend_destination`, and `recommend_comfort_action`.
- Update `invoke` to include diagnostics in `GraphRunResult`.

- [ ] **Step 4: Run runtime tests**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_graph_runtime tests.test_dialogue_runtime -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/graph_state.py src/car_agent/graph_runtime.py tests/test_graph_runtime.py tests/test_dialogue_runtime.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: route broad requests through interaction layer"
```

---

### Task 4: API And Dashboard Diagnostics

**Files:**
- Modify: `src/car_agent/api.py`
- Modify: `src/car_agent/static/app.js`
- Test: `tests/test_api.py`
- Test: `tests/test_dashboard.py`

- [ ] **Step 1: Write failing API diagnostics test**

Append to `tests/test_api.py`:

```python
    def test_chat_exposes_interaction_diagnostics(self):
        response = self.client.post("/chat", json={"text": "我想要去大理游玩，帮我规划一下路线"})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["need_category"], "trip_planning")
        self.assertEqual(body["response_strategy"], "suggest_then_offer_action")
        self.assertTrue(body["pending_suggestion"])
        self.assertEqual(body["vehicle_state"]["navigation_target"], "")
```

- [ ] **Step 2: Run API tests to verify failure**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_api -v
```

Expected: fail because response model lacks diagnostics.

- [ ] **Step 3: Add API response fields and dashboard badges**

In `src/car_agent/api.py`, extend `ChatResponse`:

```python
    need_category: str = ""
    response_strategy: str = ""
    pending_suggestion: bool = False
```

In `chat`, pass fields from `result`:

```python
        need_category=result.need_category,
        response_strategy=result.response_strategy,
        pending_suggestion=result.pending_suggestion,
```

In `src/car_agent/static/app.js`, update `applyResponse`:

```javascript
    el.dialogueBadge.textContent = `state: ${response.dialogue_state} / need: ${response.need_category || "unknown"} / strategy: ${response.response_strategy || "unknown"} / planner: ${response.planner_source || "unknown"}`;
```

- [ ] **Step 4: Run API and dashboard tests**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_api tests.test_dashboard -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/api.py src/car_agent/static/app.js tests/test_api.py tests/test_dashboard.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: expose interaction diagnostics"
```

---

### Task 5: LLM Prompt Guardrails And Hybrid Over-Execution Tests

**Files:**
- Modify: `src/car_agent/planner.py`
- Modify: `src/car_agent/graph_runtime.py`
- Test: `tests/test_planner.py`
- Test: `tests/test_graph_runtime.py`

- [ ] **Step 1: Write tests for over-eager LLM navigation**

Append to `tests/test_graph_runtime.py`:

```python
    def test_over_eager_llm_navigation_for_planning_text_is_downgraded(self):
        runtime = CarAgentGraphRuntime(
            planner=FakePlanner(
                ToolPlan(
                    intent=IntentType.VEHICLE_CONTROL,
                    tool="navigate_to",
                    args={"target": "大理"},
                    risk_level=RiskLevel.MEDIUM,
                    requires_local_gate=True,
                )
            )
        )

        result = runtime.invoke("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(runtime.vehicle.state.navigation_target, "")
        self.assertEqual(result.need_category, "trip_planning")
        self.assertIn("大理", result.message)
```

Append to `tests/test_planner.py`:

```python
    def test_openai_prompt_mentions_planning_must_not_navigate(self):
        config = PlannerConfig(mode="llm", api_key="test-key", base_url="https://api.deepseek.com", model="deepseek-v4-flash")
        planner = OpenAICompatiblePlanner(config)
        planner.available = True
        client = RecordingChatClient(
            '{"intent":"online_qa","tool":"plan_trip","args":{"destination":"大理"},'
            '"risk_level":"low","requires_local_gate":false,"user_confirmation_text":""}'
        )
        planner._client = client

        plan = planner.plan("我想要去大理游玩，帮我规划一下路线")

        self.assertEqual(plan.tool, "plan_trip")
        self.assertIn("planning", client.prompt.lower())
        self.assertIn("do not use navigate_to", client.prompt.lower())
```

Add helper:

```python
class RecordingChatClient:
    def __init__(self, content):
        self._content = content
        self.prompt = ""

    def invoke(self, prompt):
        self.prompt = prompt
        return type("FakeResponse", (), {"content": self._content})()
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_graph_runtime tests.test_planner -v
```

Expected: fail until prompt and runtime downgrade are implemented.

- [ ] **Step 3: Strengthen prompt and runtime downgrade**

In `src/car_agent/planner.py`, add prompt guidance:

```python
            "Important distinction: planning/recommendation/comfort requests are not direct vehicle control. "
            "If the user asks to plan a trip, arrange a route, recommend places, or discuss an itinerary, "
            "use online_qa with plan_trip or recommend_destination. Do not use navigate_to unless the user "
            "explicitly asks to navigate, start navigation, or take them to a destination. "
            "For comfort advice such as stuffy cabin or fatigue, use recommend_comfort_action unless the user "
            "explicitly asks for a concrete vehicle action. "
```

In `src/car_agent/graph_runtime.py`, ensure interaction decisions with `skip_planner` bypass the external planner. The `NeedAnalyzer` should classify trip planning before planner execution, so even an injected over-eager planner should not mutate state for planning text.

- [ ] **Step 4: Run planner/runtime tests**

Run:

```powershell
conda run -n caragent python -m unittest tests.test_graph_runtime tests.test_planner -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent add src/car_agent/planner.py src/car_agent/graph_runtime.py tests/test_planner.py tests/test_graph_runtime.py
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "feat: guard llm planning from over-executing"
```

---

### Task 6: Full Verification And Documentation

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Document interaction behavior**

Add to `README.md` under Agent mode or HTTP usage:

```markdown
## 智能交互层

系统会先识别用户真实需求，再决定回答、追问、建议下一步或执行车控工具。

- `我想要去大理游玩，帮我规划一下路线`：返回路线/游玩建议，不直接导航。
- `开始导航`：如果上一轮有导航建议，才执行导航工具。
- `车里有点闷`：先建议通风并询问是否打开车窗。
- `导航到大理`：明确导航命令会直接进入本地工具和安全网关。

`/chat` 返回 `need_category`、`response_strategy`、`pending_suggestion`，用于判断系统为什么这样响应。
```

- [ ] **Step 2: Run full test suite**

Run:

```powershell
conda run -n caragent python -m unittest discover -s tests -v
conda run -n caragent python -m compileall -q src tests
```

Expected: all tests pass and compileall exits 0.

- [ ] **Step 3: Run HTTP smoke test**

Run a local server and test:

```powershell
$p = Start-Process -FilePath conda -ArgumentList @('run','-n','caragent','python','-m','uvicorn','car_agent.api:app','--host','127.0.0.1','--port','8125') -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 4
$trip = Invoke-RestMethod -Uri 'http://127.0.0.1:8125/chat' -Method Post -ContentType 'application/json; charset=utf-8' -Body '{"text":"\u6211\u60f3\u8981\u53bb\u5927\u7406\u6e38\u73a9\uff0c\u5e2e\u6211\u89c4\u5212\u4e00\u4e0b\u8def\u7ebf"}'
$nav = Invoke-RestMethod -Uri 'http://127.0.0.1:8125/chat' -Method Post -ContentType 'application/json; charset=utf-8' -Body (@{session_id=$trip.session_id;text="开始导航"} | ConvertTo-Json -Compress)
Stop-Process -Id $p.Id -Force
```

Expected:

- `$trip.need_category` is `trip_planning`
- `$trip.vehicle_state.navigation_target` is empty
- `$nav.vehicle_state.navigation_target` is `大理`

- [ ] **Step 4: Commit docs and final fixes**

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent add README.md
git -c safe.directory=D:/data/pycharmproject/CarAgent commit -m "docs: explain intelligent interaction behavior"
```

- [ ] **Step 5: Final status**

Run:

```powershell
git -c safe.directory=D:/data/pycharmproject/CarAgent status --short
```

Expected: no output.


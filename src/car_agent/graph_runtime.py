from __future__ import annotations

import pickle
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Iterator

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph

from car_agent.graph_state import CarAgentGraphState
from car_agent.interaction import (
    InteractionDecision,
    NeedAnalyzer,
    NeedCategory,
    PendingSuggestion,
    ResponseStrategyType,
    RuleBasedActionPlanner,
    accepts_pending_suggestion,
)
from car_agent.knowledge import KnowledgeService
from car_agent.models import DialogueState, GatewayDecisionType, IntentType, RiskLevel, ToolPlan, VehicleState
from car_agent.planner import Planner, build_planner_from_env
from car_agent.safety_gateway import SafetyGateway
from car_agent.session_snapshot import SessionSnapshot
from car_agent.tool_registry import ToolRegistry, ValidationError
from car_agent.vehicle_simulator import VehicleSimulator


PARAMETER_ERROR = "\u8fd9\u4e2a\u64cd\u4f5c\u7684\u53c2\u6570\u4e0d\u7b26\u5408\u8f66\u8f86\u5b89\u5168\u89c4\u5219\u3002"
CHAT_RESPONSE = "\u6211\u5728\uff0c\u8fd9\u4e2a\u95ee\u9898\u6211\u53ef\u4ee5\u966a\u4f60\u804a\u3002"
OFFLINE_RESPONSE = "\u5f53\u524d\u7f51\u7edc\u4e0d\u53ef\u7528\uff0c\u6682\u65f6\u65e0\u6cd5\u83b7\u53d6\u5728\u7ebf\u7ed3\u679c\u3002"


@dataclass(frozen=True)
class GraphRunResult:
    message: str
    dialogue_state: DialogueState
    pending_confirmation: bool
    vehicle_state: VehicleState
    events: tuple[str, ...]
    planner_source: str
    planner_error: str
    need_category: str
    response_strategy: str
    pending_suggestion: bool


class CheckpointFactory:
    def create(self) -> InMemorySaver:
        return InMemorySaver(serde=PickleSerializer())


class PickleSerializer:
    def dumps_typed(self, obj) -> tuple[str, bytes]:
        return "pickle", pickle.dumps(obj)

    def loads_typed(self, data: tuple[str, bytes]):
        return pickle.loads(data[1])


class CarAgentGraphRuntime:
    def __init__(
        self,
        vehicle_state: VehicleState | None = None,
        planner: Planner | None = None,
        registry: ToolRegistry | None = None,
        checkpointer_factory: CheckpointFactory | None = None,
    ):
        self.state = DialogueState.IDLE
        self.registry = registry or ToolRegistry.default()
        self.gateway = SafetyGateway(self.registry)
        self.vehicle = VehicleSimulator(vehicle_state or VehicleState())
        self.knowledge = KnowledgeService()
        self.planner = planner or build_planner_from_env()
        self.need_analyzer = NeedAnalyzer()
        self.action_planner = RuleBasedActionPlanner()
        self._counter = 0
        self._graph_turn = 0
        self._pending_plan: ToolPlan | None = None
        self._pending_suggestion: PendingSuggestion | None = None
        self._checkpointer = (checkpointer_factory or CheckpointFactory()).create()
        self._graph = self._build_graph()

    def invoke(self, user_text: str, user_confirmed: bool = False) -> GraphRunResult:
        result = self._graph.invoke(
            self._initial_state(user_text, user_confirmed),
            config=self._next_config(),
        )
        return self._apply_graph_result(result)

    def stream(
        self,
        user_text: str,
        user_confirmed: bool = False,
    ) -> Iterator[tuple[str, GraphRunResult | None]]:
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

    def snapshot(self, session_id: str, updated_at: datetime) -> SessionSnapshot:
        return SessionSnapshot(
            schema_version=1,
            session_id=session_id,
            dialogue_state=self.state,
            vehicle_state=VehicleState(**asdict(self.vehicle.state)),
            pending_plan=self._copy_plan(self._pending_plan),
            pending_suggestion=self._copy_suggestion(self._pending_suggestion),
            command_counter=self._counter,
            updated_at=updated_at,
        )

    @classmethod
    def from_snapshot(
        cls,
        snapshot: SessionSnapshot,
        **kwargs,
    ) -> CarAgentGraphRuntime:
        runtime = cls(
            vehicle_state=VehicleState(**asdict(snapshot.vehicle_state)),
            **kwargs,
        )
        runtime.state = snapshot.dialogue_state
        runtime._pending_plan = cls._copy_plan(snapshot.pending_plan)
        runtime._pending_suggestion = cls._copy_suggestion(snapshot.pending_suggestion)
        runtime._counter = snapshot.command_counter
        return runtime

    def _initial_state(
        self,
        user_text: str,
        user_confirmed: bool,
    ) -> CarAgentGraphState:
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
        return {
            "configurable": {
                "thread_id": f"car-agent-runtime-{id(self)}-{self._graph_turn}",
            }
        }

    def _apply_graph_result(self, result: CarAgentGraphState) -> GraphRunResult:
        self.state = result["dialogue_state"]
        self._pending_plan = result.get("pending_plan")
        self._pending_suggestion = result.get("pending_suggestion")
        return GraphRunResult(
            message=result.get("message", ""),
            dialogue_state=self.state,
            pending_confirmation=bool(result.get("pending_confirmation", False)),
            vehicle_state=self.vehicle.state,
            events=tuple(result.get("events", [])),
            planner_source=getattr(self.planner, "last_source", ""),
            planner_error=getattr(self.planner, "last_error", ""),
            need_category=self._resolve_need_category(result),
            response_strategy=getattr(result.get("interaction_decision"), "strategy", ""),
            pending_suggestion=self._pending_suggestion is not None,
        )

    @staticmethod
    def _copy_plan(plan: ToolPlan | None) -> ToolPlan | None:
        if plan is None:
            return None
        return ToolPlan(
            intent=plan.intent,
            tool=plan.tool,
            args=dict(plan.args),
            risk_level=plan.risk_level,
            requires_local_gate=plan.requires_local_gate,
            user_confirmation_text=plan.user_confirmation_text,
        )

    @staticmethod
    def _copy_suggestion(
        suggestion: PendingSuggestion | None,
    ) -> PendingSuggestion | None:
        if suggestion is None:
            return None
        return PendingSuggestion(
            kind=suggestion.kind,
            tool=suggestion.tool,
            args=dict(suggestion.args),
            message=suggestion.message,
        )

    @staticmethod
    def _resolve_need_category(state: CarAgentGraphState) -> str:
        category = getattr(state.get("user_need"), "category", None)
        if category not in (None, NeedCategory.CHAT):
            return category.value

        plan = state.get("plan")
        intent_categories = {
            IntentType.VEHICLE_CONTROL: NeedCategory.DIRECT_CONTROL,
            IntentType.VEHICLE_QUERY: NeedCategory.VEHICLE_QUERY,
            IntentType.ONLINE_QA: NeedCategory.INFORMATION,
            IntentType.MANUAL_QA: NeedCategory.INFORMATION,
        }
        resolved = intent_categories.get(getattr(plan, "intent", None), category)
        return getattr(resolved, "value", "")

    def _build_graph(self):
        graph = StateGraph(CarAgentGraphState)
        graph.add_node("normalize_input", self._normalize_input)
        graph.add_node("analyze_need", self._analyze_need)
        graph.add_node("choose_strategy", self._choose_strategy)
        graph.add_node("generate_response_or_plan", self._generate_response_or_plan)
        graph.add_node("plan_intent", self._plan_intent)
        graph.add_node("validate_plan", self._validate_plan)
        graph.add_node("route_by_intent", self._route_by_intent)
        graph.add_node("check_online_availability", self._check_online_availability)
        graph.add_node("safety_gate", self._safety_gate)
        graph.add_node("await_confirmation", self._await_confirmation)
        graph.add_node("execute_vehicle_tool", self._execute_vehicle_tool)
        graph.add_node("answer_information", self._answer_information)
        graph.add_node("finalize_response", self._finalize_response)

        graph.set_entry_point("normalize_input")
        graph.add_edge("normalize_input", "analyze_need")
        graph.add_edge("analyze_need", "choose_strategy")
        graph.add_edge("choose_strategy", "generate_response_or_plan")
        graph.add_edge("generate_response_or_plan", "plan_intent")
        graph.add_edge("plan_intent", "validate_plan")
        graph.add_edge("validate_plan", "route_by_intent")
        graph.add_conditional_edges(
            "route_by_intent",
            self._route_after_intent,
            {
                "finalize_response": "finalize_response",
                "check_online_availability": "check_online_availability",
                "safety_gate": "safety_gate",
            },
        )
        graph.add_conditional_edges(
            "check_online_availability",
            self._route_after_online_check,
            {
                "answer_information": "answer_information",
                "finalize_response": "finalize_response",
            },
        )
        graph.add_conditional_edges(
            "safety_gate",
            self._route_after_safety,
            {
                "await_confirmation": "await_confirmation",
                "execute_vehicle_tool": "execute_vehicle_tool",
                "finalize_response": "finalize_response",
            },
        )
        graph.add_edge("await_confirmation", "finalize_response")
        graph.add_edge("execute_vehicle_tool", "finalize_response")
        graph.add_edge("answer_information", "finalize_response")
        graph.add_edge("finalize_response", END)
        return graph.compile(checkpointer=self._checkpointer)

    def _normalize_input(self, state: CarAgentGraphState) -> CarAgentGraphState:
        return {
            "normalized_text": state.get("user_text", "").strip(),
            "dialogue_state": DialogueState.UNDERSTANDING,
            "events": self._append_event(state, "understanding"),
        }

    def _analyze_need(self, state: CarAgentGraphState) -> CarAgentGraphState:
        text = state.get("normalized_text", "")
        if (
            self._pending_suggestion is not None
            and not (state.get("user_confirmed") and state.get("pending_plan") is not None)
            and accepts_pending_suggestion(text)
        ):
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
        need = state.get("user_need")
        if need is None:
            return {}
        decision = self.action_planner.decide(need, self.vehicle.state, self._pending_suggestion)
        return {"interaction_decision": decision}

    def _generate_response_or_plan(self, state: CarAgentGraphState) -> CarAgentGraphState:
        decision = state.get("interaction_decision")
        if decision is None:
            return {}
        if decision.strategy == ResponseStrategyType.EXECUTE_TOOL:
            if decision.tool_plan is not None:
                self._pending_suggestion = None
                return {
                    "plan": decision.tool_plan,
                    "skip_planner": True,
                    "pending_suggestion": None,
                }
            self._pending_suggestion = None
            return {"pending_suggestion": None}
        if decision.strategy == ResponseStrategyType.ASK_CLARIFICATION:
            self._pending_suggestion = None
            return {
                "route": "final",
                "message": decision.message,
                "dialogue_state": DialogueState.IDLE,
                "pending_suggestion": None,
            }
        if decision.info_tool:
            self._pending_suggestion = decision.pending_suggestion
            intent = IntentType.MANUAL_QA if decision.info_tool == "recommend_comfort_action" else IntentType.ONLINE_QA
            return {
                "plan": ToolPlan(
                    intent=intent,
                    tool=decision.info_tool,
                    args=decision.info_args,
                    risk_level=RiskLevel.LOW,
                    requires_local_gate=False,
                ),
                "skip_planner": True,
                "pending_suggestion": decision.pending_suggestion,
            }
        return {}

    def _plan_intent(self, state: CarAgentGraphState) -> CarAgentGraphState:
        if state.get("route") == "final":
            return {
                "dialogue_state": state.get("dialogue_state", DialogueState.IDLE),
                "events": self._append_event(state, "planning"),
            }
        pending_plan = state.get("pending_plan")
        if state.get("skip_planner") and state.get("plan") is not None:
            plan = state["plan"]
        elif state.get("user_confirmed") and pending_plan is not None:
            plan = pending_plan
        else:
            pending_plan = None
            try:
                plan = self.planner.plan(state.get("normalized_text", ""))
            except Exception:
                plan = None
        return {
            "plan": plan,
            "pending_plan": pending_plan,
            "dialogue_state": DialogueState.PLANNING,
            "events": self._append_event(state, "planning"),
        }

    def _validate_plan(self, state: CarAgentGraphState) -> CarAgentGraphState:
        if state.get("route") == "final":
            return {}
        plan = state.get("plan")
        if plan is None:
            return {
                "route": "final",
                "message": PARAMETER_ERROR,
                "dialogue_state": DialogueState.FAILED,
                "pending_plan": None,
            }
        if plan.intent == IntentType.CHAT:
            return {
                "route": "final",
                "message": CHAT_RESPONSE,
                "dialogue_state": DialogueState.IDLE,
                "pending_plan": None,
            }
        if plan.intent in (IntentType.ONLINE_QA, IntentType.MANUAL_QA):
            if plan.tool is None:
                return {
                    "route": "final",
                    "message": PARAMETER_ERROR,
                    "dialogue_state": DialogueState.FAILED,
                    "pending_plan": None,
                }
            try:
                self.registry.validate(plan.tool, dict(plan.args))
            except ValidationError:
                return {
                    "route": "final",
                    "message": PARAMETER_ERROR,
                    "dialogue_state": DialogueState.FAILED,
                    "pending_plan": None,
                }
        return {}

    def _route_by_intent(self, state: CarAgentGraphState) -> CarAgentGraphState:
        if state.get("route") == "final":
            return {}
        plan = state["plan"]
        if plan.intent in (IntentType.ONLINE_QA, IntentType.MANUAL_QA):
            return {"route": "information"}
        return {"route": "vehicle"}

    def _check_online_availability(self, state: CarAgentGraphState) -> CarAgentGraphState:
        plan = state["plan"]
        if plan.intent == IntentType.ONLINE_QA and not self.vehicle.state.network_available:
            return {
                "route": "final",
                "message": OFFLINE_RESPONSE,
                "dialogue_state": DialogueState.DEGRADED,
                "pending_plan": None,
            }
        return {"route": "information"}

    def _answer_information(self, state: CarAgentGraphState) -> CarAgentGraphState:
        plan = state["plan"]
        if plan.tool == "search_weather":
            message = self.knowledge.search_weather(str(plan.args["location"]))
        elif plan.tool == "search_charging_stations":
            message = self.knowledge.search_charging_stations()
        elif plan.tool == "retrieve_vehicle_manual":
            message = self.knowledge.retrieve_vehicle_manual(str(plan.args["query"]))
        elif plan.tool == "plan_trip":
            message = self.knowledge.plan_trip(str(plan.args["destination"]))
        elif plan.tool == "recommend_destination":
            message = self.knowledge.recommend_destination(str(plan.args.get("preference", "")))
        elif plan.tool == "recommend_comfort_action":
            message = self.knowledge.recommend_comfort_action(str(plan.args["symptom"]))
        else:
            message = PARAMETER_ERROR
        return {
            "message": message,
            "dialogue_state": DialogueState.IDLE if message != PARAMETER_ERROR else DialogueState.FAILED,
            "pending_plan": None,
            "events": self._append_event(state, "tool"),
        }

    def _safety_gate(self, state: CarAgentGraphState) -> CarAgentGraphState:
        plan = state["plan"]
        decision = self.gateway.decide(
            plan,
            self.vehicle.state,
            user_confirmed=bool(state.get("user_confirmed") and state.get("pending_plan") is not None),
        )
        updates: CarAgentGraphState = {
            "gateway_decision": decision,
            "events": self._append_event(state, "safety"),
        }
        if decision.decision == GatewayDecisionType.CONFIRM:
            updates.update(
                {
                    "route": "confirm",
                    "message": decision.message_for_user,
                    "dialogue_state": DialogueState.AWAITING_CONFIRM,
                }
            )
        elif decision.decision == GatewayDecisionType.REJECT:
            updates.update(
                {
                    "route": "final",
                    "message": decision.message_for_user,
                    "dialogue_state": DialogueState.FAILED,
                    "pending_plan": None,
                }
            )
        else:
            updates["route"] = "execute"
        return updates

    def _await_confirmation(self, state: CarAgentGraphState) -> CarAgentGraphState:
        return {
            "pending_plan": state["plan"],
            "pending_confirmation": True,
            "dialogue_state": DialogueState.AWAITING_CONFIRM,
        }

    def _execute_vehicle_tool(self, state: CarAgentGraphState) -> CarAgentGraphState:
        self._counter += 1
        result = self.vehicle.execute(f"cmd_{self._counter:03d}", state["plan"])
        return {
            "message": result.message_for_user,
            "dialogue_state": DialogueState.IDLE if result.status == "success" else DialogueState.FAILED,
            "pending_plan": None,
            "pending_confirmation": False,
            "events": self._append_event(state, "tool"),
        }

    def _finalize_response(self, state: CarAgentGraphState) -> CarAgentGraphState:
        return {
            "events": self._append_event(state, "final"),
            "pending_confirmation": bool(state.get("pending_plan") is not None),
        }

    def _route_after_intent(self, state: CarAgentGraphState) -> str:
        route = state.get("route")
        if route == "final":
            return "finalize_response"
        if route == "information":
            return "check_online_availability"
        return "safety_gate"

    def _route_after_online_check(self, state: CarAgentGraphState) -> str:
        if state.get("route") == "final":
            return "finalize_response"
        return "answer_information"

    def _route_after_safety(self, state: CarAgentGraphState) -> str:
        route = state.get("route")
        if route == "confirm":
            return "await_confirmation"
        if route == "execute":
            return "execute_vehicle_tool"
        return "finalize_response"

    def _append_event(self, state: CarAgentGraphState, event: str) -> list[str]:
        return [*state.get("events", []), event]

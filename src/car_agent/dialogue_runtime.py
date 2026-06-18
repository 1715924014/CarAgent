from __future__ import annotations

from car_agent.knowledge import KnowledgeService
from car_agent.models import DialogueState, GatewayDecisionType, IntentType, ToolPlan, VehicleState
from car_agent.orchestrator import Orchestrator
from car_agent.safety_gateway import SafetyGateway
from car_agent.tool_registry import ToolRegistry, ValidationError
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
        self._pending_plan: ToolPlan | None = None

    def handle(self, user_text: str, user_confirmed: bool = False) -> str:
        if user_confirmed and self._pending_plan is not None:
            plan = self._pending_plan
            self._pending_plan = None
            return self._execute_vehicle_plan(plan, user_confirmed=True)

        user_confirmed = False

        # MVP confirmation behavior: a fresh unconfirmed command abandons any
        # prior pending action so a later generic confirmation cannot execute it.
        self._pending_plan = None

        self.state = DialogueState.UNDERSTANDING
        plan = self.orchestrator.plan(user_text)

        self.state = DialogueState.PLANNING

        if plan.intent == IntentType.CHAT:
            self.state = DialogueState.SPEAKING
            self.state = DialogueState.IDLE
            return "我在，这个问题我可以陪你聊。"

        if plan.intent in (IntentType.ONLINE_QA, IntentType.MANUAL_QA):
            invalid_response = self._validate_information_plan(plan)
            if invalid_response is not None:
                return invalid_response

        if plan.tool == "search_weather":
            if not self.vehicle.state.network_available:
                return self._degraded_online_response()
            self.state = DialogueState.SPEAKING
            answer = self.knowledge.search_weather(str(plan.args["location"]))
            self.state = DialogueState.IDLE
            return answer

        if plan.tool == "search_charging_stations":
            if not self.vehicle.state.network_available:
                return self._degraded_online_response()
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
            self._pending_plan = plan
            self.state = DialogueState.AWAITING_CONFIRM
            return decision.message_for_user
        if decision.decision == GatewayDecisionType.REJECT:
            self._pending_plan = None
            self.state = DialogueState.FAILED
            return decision.message_for_user

        return self._execute_allowed_plan(plan)

    def _validate_information_plan(self, plan: ToolPlan) -> str | None:
        if plan.tool is None:
            self.state = DialogueState.FAILED
            return "这个操作的参数不符合车辆安全规则。"
        try:
            self.registry.validate(plan.tool, plan.args)
        except ValidationError:
            self.state = DialogueState.FAILED
            return "这个操作的参数不符合车辆安全规则。"
        return None

    def _degraded_online_response(self) -> str:
        self.state = DialogueState.DEGRADED
        return "当前网络不可用，暂时无法获取在线结果。"

    def _execute_vehicle_plan(self, plan: ToolPlan, user_confirmed: bool = False) -> str:
        decision = self.gateway.decide(plan, self.vehicle.state, user_confirmed=user_confirmed)
        if decision.decision == GatewayDecisionType.CONFIRM:
            self._pending_plan = plan
            self.state = DialogueState.AWAITING_CONFIRM
            return decision.message_for_user
        if decision.decision == GatewayDecisionType.REJECT:
            self._pending_plan = None
            self.state = DialogueState.FAILED
            return decision.message_for_user

        return self._execute_allowed_plan(plan)

    def _execute_allowed_plan(self, plan: ToolPlan) -> str:
        self._pending_plan = None
        self.state = DialogueState.EXECUTING_TOOL
        self._counter += 1
        result = self.vehicle.execute(f"cmd_{self._counter:03d}", plan)

        self.state = DialogueState.SPEAKING
        message = result.message_for_user
        self.state = DialogueState.IDLE
        return message

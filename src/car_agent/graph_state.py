from __future__ import annotations

from typing import TypedDict

from car_agent.models import DialogueState, GatewayDecision, ToolPlan, VehicleState


class CarAgentGraphState(TypedDict, total=False):
    user_text: str
    normalized_text: str
    user_confirmed: bool
    vehicle_state: VehicleState
    plan: ToolPlan | None
    pending_plan: ToolPlan | None
    gateway_decision: GatewayDecision | None
    message: str
    dialogue_state: DialogueState
    events: list[str]
    route: str
    pending_confirmation: bool

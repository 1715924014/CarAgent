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
    def from_json(cls, value: str) -> SessionSnapshot:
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
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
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

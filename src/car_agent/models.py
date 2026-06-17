from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping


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
    args: Mapping[str, Any] = field(default_factory=dict)
    risk_level: RiskLevel = RiskLevel.LOW
    requires_local_gate: bool = False
    user_confirmation_text: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "args", MappingProxyType(dict(self.args)))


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
    vehicle_state_delta: Mapping[str, Any] = field(default_factory=dict)
    reason_code: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "vehicle_state_delta",
            MappingProxyType(dict(self.vehicle_state_delta)),
        )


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

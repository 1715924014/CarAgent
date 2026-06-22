from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from car_agent.models import FrozenDict, RiskLevel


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
    args: Mapping[str, ArgRule]

    def __post_init__(self) -> None:
        object.__setattr__(self, "args", FrozenDict(self.args))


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
                    "position": ArgRule(str, enum=("passenger",)),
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
            "search_charging_stations": ToolMetadata(
                name="search_charging_stations",
                category="online_qa",
                risk_level=RiskLevel.LOW,
                permission="online_search",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={},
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
            "plan_trip": ToolMetadata(
                name="plan_trip",
                category="online_qa",
                risk_level=RiskLevel.LOW,
                permission="online_search",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={
                    "destination": ArgRule(str),
                    "origin": ArgRule(str, required=False),
                    "preferences": ArgRule(str, required=False),
                },
            ),
            "recommend_destination": ToolMetadata(
                name="recommend_destination",
                category="online_qa",
                risk_level=RiskLevel.LOW,
                permission="online_search",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={"preference": ArgRule(str, required=False)},
            ),
            "recommend_comfort_action": ToolMetadata(
                name="recommend_comfort_action",
                category="manual_qa",
                risk_level=RiskLevel.LOW,
                permission="local_advice",
                requires_local_gate=False,
                requires_user_confirm_when_driving=False,
                args={"symptom": ArgRule(str)},
            ),
        }
        return cls(tools)

    def get(self, name: str) -> ToolMetadata:
        if name not in self._tools:
            raise ValidationError("UNKNOWN_TOOL")
        return self._tools[name]

    def validate(self, name: str, args: dict[str, Any]) -> None:
        metadata = self.get(name)
        for arg_name in sorted(args.keys() - metadata.args.keys()):
            raise ValidationError(f"UNKNOWN_ARG:{arg_name}")
        for arg_name, rule in metadata.args.items():
            if rule.required and arg_name not in args:
                raise ValidationError(f"MISSING_ARG:{arg_name}")
            if arg_name not in args:
                continue
            value = args[arg_name]
            if rule.kind is int and isinstance(value, bool):
                raise ValidationError(f"ARG_TYPE:{arg_name}")
            if not isinstance(value, rule.kind):
                raise ValidationError(f"ARG_TYPE:{arg_name}")
            if rule.enum is not None and value not in rule.enum:
                raise ValidationError(f"ARG_ENUM:{arg_name}")
            if rule.minimum is not None and value < rule.minimum:
                raise ValidationError(f"ARG_OUT_OF_RANGE:{arg_name}")
            if rule.maximum is not None and value > rule.maximum:
                raise ValidationError(f"ARG_OUT_OF_RANGE:{arg_name}")

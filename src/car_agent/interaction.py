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
        r"去(?P<dest>[\u4e00-\u9fa5A-Za-z0-9·]{2,12}?)(?:游玩|玩|旅行|旅游|，|,|。|$)",
        r"导航到(?P<dest>[\u4e00-\u9fa5A-Za-z0-9·]{2,12})",
        r"带我去(?P<dest>[\u4e00-\u9fa5A-Za-z0-9·]{2,12})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group("dest").strip()
    return ""

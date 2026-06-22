from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Protocol

from car_agent.models import IntentType, RiskLevel, ToolPlan
from car_agent.orchestrator import Orchestrator
from car_agent.tool_registry import ToolRegistry, ValidationError


class Planner(Protocol):
    def plan(self, user_text: str) -> ToolPlan:
        pass


@dataclass(frozen=True)
class PlannerConfig:
    mode: str = "rules"
    api_key: str | None = None
    base_url: str | None = None
    model: str = "gpt-4.1-mini"


class RuleBasedPlanner:
    def __init__(self, orchestrator: Orchestrator | None = None):
        self._orchestrator = orchestrator or Orchestrator()
        self.last_source = "rules"
        self.last_error = ""

    def plan(self, user_text: str) -> ToolPlan:
        self.last_source = "rules"
        self.last_error = ""
        return self._orchestrator.plan(user_text)


class OpenAICompatiblePlanner:
    def __init__(self, config: PlannerConfig):
        self._config = config
        self.available = bool(config.api_key)
        self._client = None
        self.last_source = "llm"
        self.last_error = ""
        if self.available:
            try:
                from langchain_openai import ChatOpenAI

                kwargs = {"model": config.model, "api_key": config.api_key, "temperature": 0}
                if config.base_url:
                    kwargs["base_url"] = config.base_url
                self._client = ChatOpenAI(**kwargs)
            except Exception as exc:
                self.available = False
                self.last_error = str(exc)

    def plan(self, user_text: str) -> ToolPlan:
        if not self.available or self._client is None:
            self.last_error = "OpenAI-compatible planner is not configured"
            raise RuntimeError("OpenAI-compatible planner is not configured")

        prompt = (
            "You are a vehicle assistant planner. Return only JSON, no markdown. "
            "Allowed intent values: vehicle_control, vehicle_query, online_qa, manual_qa, chat. "
            "Allowed tool values: set_hvac_temperature, open_window, navigate_to, play_media, "
            "query_vehicle_state, search_weather, search_charging_stations, retrieve_vehicle_manual, "
            "plan_trip, recommend_destination, recommend_comfort_action, or null. "
            "Important distinction: planning/recommendation/comfort requests are not direct vehicle control. "
            "If the user asks to plan a trip, arrange a route, recommend places, or discuss an itinerary, "
            "use online_qa with plan_trip or recommend_destination. Do not use navigate_to unless the user "
            "explicitly asks to navigate, start navigation, or take them to a destination. "
            "For comfort advice such as stuffy cabin or fatigue, use manual_qa with recommend_comfort_action "
            "unless the user explicitly asks for a concrete vehicle action. "
            "Required JSON fields: intent, tool, args, risk_level, requires_local_gate, user_confirmation_text. "
            "For set_hvac_temperature args must include zone and temperature_c. "
            "For open_window args must include position='passenger' and percentage. "
            "For navigate_to args must include target. "
            "For play_media args must include query. "
            "For search_weather args must include location. "
            "For retrieve_vehicle_manual args must include query. "
            "For plan_trip args must include destination. "
            "For recommend_comfort_action args must include symptom. "
            "User text: "
            f"{user_text!r}"
        )
        response = self._client.invoke(prompt)
        content = getattr(response, "content", "")
        data = _loads_json_object(str(content))
        self.last_source = "llm"
        self.last_error = ""
        return ToolPlan(
            intent=IntentType(data["intent"]),
            tool=data.get("tool"),
            args=data.get("args", {}),
            risk_level=RiskLevel(data.get("risk_level", RiskLevel.LOW.value)),
            requires_local_gate=bool(data.get("requires_local_gate", False)),
            user_confirmation_text=str(data.get("user_confirmation_text", "")),
        )


class HybridPlanner:
    def __init__(
        self,
        primary: Planner,
        fallback: Planner,
        registry: ToolRegistry | None = None,
    ):
        self._primary = primary
        self._fallback = fallback
        self._registry = registry or ToolRegistry.default()
        self.last_source = ""
        self.last_error = ""

    def plan(self, user_text: str) -> ToolPlan:
        try:
            plan = self._primary.plan(user_text)
            if plan.tool is not None:
                self._registry.validate(plan.tool, dict(plan.args))
            self.last_source = "llm"
            self.last_error = ""
            return plan
        except Exception as exc:
            self.last_source = "rules_fallback"
            self.last_error = str(exc)
            return self._fallback.plan(user_text)


def build_planner_from_env() -> Planner:
    config = PlannerConfig(
        mode=os.getenv("CAR_AGENT_AGENT_MODE", "rules").strip().lower() or "rules",
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL"),
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
    )
    rules = RuleBasedPlanner()
    if config.mode == "rules":
        return rules
    llm = OpenAICompatiblePlanner(config)
    if config.mode == "hybrid":
        return HybridPlanner(primary=llm, fallback=rules)
    return llm


def _loads_json_object(content: str) -> dict:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.IGNORECASE)
        stripped = re.sub(r"\s*```$", "", stripped)
    if not stripped.startswith("{"):
        match = re.search(r"\{.*\}", stripped, flags=re.DOTALL)
        if match:
            stripped = match.group(0)
    data = json.loads(stripped)
    if not isinstance(data, dict):
        raise ValueError("LLM response must be a JSON object")
    return data

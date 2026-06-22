from __future__ import annotations

import json
import os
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

    def plan(self, user_text: str) -> ToolPlan:
        return self._orchestrator.plan(user_text)


class OpenAICompatiblePlanner:
    def __init__(self, config: PlannerConfig):
        self._config = config
        self.available = bool(config.api_key)
        self._client = None
        if self.available:
            try:
                from langchain_openai import ChatOpenAI

                kwargs = {"model": config.model, "api_key": config.api_key}
                if config.base_url:
                    kwargs["base_url"] = config.base_url
                self._client = ChatOpenAI(**kwargs)
            except Exception:
                self.available = False

    def plan(self, user_text: str) -> ToolPlan:
        if not self.available or self._client is None:
            raise RuntimeError("OpenAI-compatible planner is not configured")

        prompt = (
            "Return only JSON for a vehicle assistant ToolPlan. "
            "Fields: intent, tool, args, risk_level, requires_local_gate, "
            "user_confirmation_text. User text: "
            f"{user_text!r}"
        )
        response = self._client.invoke(prompt)
        content = getattr(response, "content", "")
        data = json.loads(str(content))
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

    def plan(self, user_text: str) -> ToolPlan:
        try:
            plan = self._primary.plan(user_text)
            if plan.tool is not None:
                self._registry.validate(plan.tool, dict(plan.args))
            return plan
        except (KeyError, RuntimeError, ValueError, ValidationError, json.JSONDecodeError):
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

from __future__ import annotations

import re

from car_agent.models import IntentType, RiskLevel, ToolPlan


def _is_blocked_window_control_text(text: str) -> bool:
    return any(token in text for token in ("不要", "别", "不")) or any(
        token in text for token in ("打不开", "怎么办", "故障", "失灵")
    )


class Orchestrator:
    def plan(self, user_text: str) -> ToolPlan:
        text = user_text.strip()

        if "胎压" in text or "报警" in text:
            return ToolPlan(
                intent=IntentType.MANUAL_QA,
                tool="retrieve_vehicle_manual",
                args={"query": text},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        if "车辆状态" in text or "车况" in text:
            return ToolPlan(
                intent=IntentType.VEHICLE_QUERY,
                tool="query_vehicle_state",
                args={},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        hvac_match = re.search(r"空调.*?(\d{1,2})\s*度", text)
        if hvac_match:
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="set_hvac_temperature",
                args={"zone": "front", "temperature_c": int(hvac_match.group(1))},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text=f"我来把空调调到 {hvac_match.group(1)} 度。",
            )

        if "冷" in text:
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="set_hvac_temperature",
                args={"zone": "front", "temperature_c": 25},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text="我来把空调调暖一点。",
            )

        if (
            "车窗" in text
            and ("打开" in text or "开" in text)
            and not _is_blocked_window_control_text(text)
        ):
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="open_window",
                args={"position": "passenger", "percentage": 30},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text="我来打开副驾车窗一点。",
            )

        if "充电站" in text and any(token in text for token in ("导航", "带我去", "去", "到")):
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="navigate_to",
                args={"target": "最近的充电站"},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
                user_confirmation_text="我来导航到最近的充电站。",
            )

        if "充电站" in text:
            return ToolPlan(
                intent=IntentType.ONLINE_QA,
                tool="search_charging_stations",
                args={},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        if "天气" in text:
            return ToolPlan(
                intent=IntentType.ONLINE_QA,
                tool="search_weather",
                args={"location": "目的地"},
                risk_level=RiskLevel.LOW,
                requires_local_gate=False,
            )

        if "音乐" in text or "轻音乐" in text:
            return ToolPlan(
                intent=IntentType.VEHICLE_CONTROL,
                tool="play_media",
                args={"query": "轻音乐"},
                risk_level=RiskLevel.MEDIUM,
                requires_local_gate=True,
            )

        return ToolPlan(
            intent=IntentType.CHAT,
            tool=None,
            args={"text": text},
            risk_level=RiskLevel.LOW,
            requires_local_gate=False,
        )

from __future__ import annotations

from car_agent.models import GatewayDecision, GatewayDecisionType, RiskLevel, ToolPlan, VehicleState
from car_agent.tool_registry import ToolRegistry, ValidationError


class SafetyGateway:
    def __init__(self, registry: ToolRegistry):
        self._registry = registry

    def decide(self, plan: ToolPlan, vehicle_state: VehicleState, user_confirmed: bool = False) -> GatewayDecision:
        if plan.tool is None:
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code="MISSING_TOOL",
                message_for_user="\u6211\u6ca1\u6709\u627e\u5230\u53ef\u4ee5\u6267\u884c\u7684\u8f66\u8f86\u80fd\u529b\u3002",
            )

        try:
            metadata = self._registry.get(plan.tool)
            self._registry.validate(plan.tool, plan.args)
        except ValidationError as exc:
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code=str(exc),
                message_for_user="\u8fd9\u4e2a\u64cd\u4f5c\u7684\u53c2\u6570\u4e0d\u7b26\u5408\u8f66\u8f86\u5b89\u5168\u89c4\u5219\u3002",
            )

        if metadata.risk_level in (RiskLevel.HIGH, RiskLevel.BLOCKED) or plan.risk_level in (
            RiskLevel.HIGH,
            RiskLevel.BLOCKED,
        ):
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code="RISK_LEVEL_BLOCKED",
                message_for_user="\u8fd9\u4e2a\u8f66\u8f86\u64cd\u4f5c\u5f53\u524d\u4e0d\u5f00\u653e\u8bed\u97f3\u63a7\u5236\u3002",
            )

        if metadata.requires_user_confirm_when_driving and vehicle_state.speed_kph > 0 and not user_confirmed:
            return GatewayDecision(
                decision=GatewayDecisionType.CONFIRM,
                reason_code="DRIVING_CONFIRMATION_REQUIRED",
                message_for_user="\u5f53\u524d\u8f66\u8f86\u884c\u9a76\u4e2d\uff0c\u6267\u884c\u8fd9\u4e2a\u64cd\u4f5c\u9700\u8981\u4f60\u518d\u6b21\u786e\u8ba4\u3002",
            )

        if not vehicle_state.driver_present:
            return GatewayDecision(
                decision=GatewayDecisionType.REJECT,
                reason_code="DRIVER_NOT_PRESENT",
                message_for_user="\u672a\u68c0\u6d4b\u5230\u9a7e\u9a76\u5458\uff0c\u4e0d\u80fd\u6267\u884c\u8fd9\u4e2a\u8f66\u8f86\u64cd\u4f5c\u3002",
            )

        return GatewayDecision(
            decision=GatewayDecisionType.ALLOW,
            reason_code="ALLOWED",
            message_for_user="\u5b89\u5168\u6821\u9a8c\u901a\u8fc7\u3002",
        )

from __future__ import annotations

from dataclasses import asdict

from car_agent.models import ToolPlan, ToolResult, VehicleState


class VehicleSimulator:
    def __init__(self, state: VehicleState | None = None):
        self.state = state or VehicleState()

    def execute(self, request_id: str, plan: ToolPlan) -> ToolResult:
        if plan.tool == "set_hvac_temperature":
            value = int(plan.args["temperature_c"])
            self.state.hvac_temperature_c = value
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={"hvac.front.temperature_c": value},
                message_for_user=f"空调已调到 {value} 度。",
            )

        if plan.tool == "open_window":
            percentage = int(plan.args["percentage"])
            position = str(plan.args["position"])
            if position == "passenger":
                self.state.passenger_window_percent = percentage
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={f"windows.{position}.percent": percentage},
                message_for_user=f"{position} 车窗已打开到 {percentage}%。",
            )

        if plan.tool == "navigate_to":
            target = str(plan.args["target"])
            self.state.navigation_target = target
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={"navigation.target": target},
                message_for_user=f"已为你导航到{target}。",
            )

        if plan.tool == "play_media":
            query = str(plan.args["query"])
            self.state.media = query
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta={"media.query": query},
                message_for_user=f"开始播放{query}。",
            )

        if plan.tool == "query_vehicle_state":
            state_snapshot = asdict(self.state)
            return ToolResult(
                request_id=request_id,
                tool=plan.tool,
                status="success",
                vehicle_state_delta=state_snapshot,
                message_for_user=(
                    f"当前车速 {self.state.speed_kph} km/h，挡位 {self.state.gear}，"
                    f"座舱温度 {self.state.cabin_temperature_c} 度，"
                    f"导航目标 {self.state.navigation_target or '未设置'}。"
                ),
            )

        return ToolResult(
            request_id=request_id,
            tool=plan.tool or "",
            status="failed",
            reason_code="UNKNOWN_EXECUTOR",
            message_for_user="这个车辆能力还没有接入执行器。",
        )

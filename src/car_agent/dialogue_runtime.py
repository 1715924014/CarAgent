from __future__ import annotations

from car_agent.graph_runtime import CarAgentGraphRuntime
from car_agent.models import VehicleState


class DialogueRuntime:
    def __init__(self, vehicle_state: VehicleState | None = None):
        self._runtime = CarAgentGraphRuntime(vehicle_state=vehicle_state)

    @property
    def state(self):
        return self._runtime.state

    @property
    def registry(self):
        return self._runtime.registry

    @property
    def gateway(self):
        return self._runtime.gateway

    @property
    def vehicle(self):
        return self._runtime.vehicle

    @property
    def knowledge(self):
        return self._runtime.knowledge

    @property
    def orchestrator(self):
        return self._runtime.planner

    @orchestrator.setter
    def orchestrator(self, value):
        self._runtime.planner = value

    def handle(self, user_text: str, user_confirmed: bool = False) -> str:
        return self._runtime.invoke(user_text, user_confirmed=user_confirmed).message

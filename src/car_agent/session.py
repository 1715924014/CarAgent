from __future__ import annotations

from uuid import uuid4

from car_agent.graph_runtime import CarAgentGraphRuntime
from car_agent.models import VehicleState


class SessionStore:
    def __init__(self):
        self._sessions: dict[str, CarAgentGraphRuntime] = {}

    def get_or_create(
        self,
        session_id: str | None = None,
        vehicle_state: VehicleState | None = None,
    ) -> tuple[str, CarAgentGraphRuntime]:
        if session_id and session_id in self._sessions:
            runtime = self._sessions[session_id]
            if vehicle_state is not None:
                runtime.vehicle.state = vehicle_state
            return session_id, runtime
        new_session_id = session_id or str(uuid4())
        runtime = CarAgentGraphRuntime(vehicle_state=vehicle_state)
        self._sessions[new_session_id] = runtime
        return new_session_id, runtime

    def count(self) -> int:
        return len(self._sessions)

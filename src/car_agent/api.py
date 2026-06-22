from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from car_agent.models import VehicleState
from car_agent.session import SessionStore


app = FastAPI(title="CarAgent LangGraph API", version="0.2.0")
session_store = SessionStore()
STATIC_DIR = Path(__file__).with_name("static")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class VehicleStatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speed_kph: int | None = None
    gear: str | None = None
    driver_present: bool | None = None
    network_available: bool | None = None
    cabin_temperature_c: int | None = None
    hvac_temperature_c: int | None = None
    hvac_fan_speed: int | None = None
    passenger_window_percent: int | None = None
    media: str | None = None
    navigation_target: str | None = None
    tire_pressure_alert: bool | None = None
    rear_left_tire_kpa: int | None = None


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str | None = None
    text: str = Field(min_length=1)
    user_confirmed: bool = False
    vehicle_state: VehicleStatePayload | None = None


class ChatResponse(BaseModel):
    session_id: str
    message: str
    dialogue_state: str
    pending_confirmation: bool
    vehicle_state: dict


def _vehicle_state_from_payload(payload: VehicleStatePayload | None) -> VehicleState | None:
    if payload is None:
        return None
    base = asdict(VehicleState())
    base.update(payload.model_dump(exclude_none=True))
    return VehicleState(**base)


@app.get("/", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    session_id, runtime = session_store.get_or_create(
        request.session_id,
        vehicle_state=_vehicle_state_from_payload(request.vehicle_state),
    )
    result = runtime.invoke(request.text, user_confirmed=request.user_confirmed)
    return ChatResponse(
        session_id=session_id,
        message=result.message,
        dialogue_state=result.dialogue_state.value,
        pending_confirmation=result.pending_confirmation,
        vehicle_state=asdict(result.vehicle_state),
    )


@app.post("/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    session_id, runtime = session_store.get_or_create(
        request.session_id,
        vehicle_state=_vehicle_state_from_payload(request.vehicle_state),
    )

    def iter_events() -> Iterator[str]:
        yield _sse("session", {"session_id": session_id})
        for event, data in runtime.stream(request.text, user_confirmed=request.user_confirmed):
            yield _sse(event, {"message": data})

    return StreamingResponse(iter_events(), media_type="text/event-stream")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

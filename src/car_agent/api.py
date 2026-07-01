from __future__ import annotations

import json
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Iterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from car_agent.graph_runtime import GraphRunResult
from car_agent.session import (
    SessionStore,
    SessionStoreError,
    build_session_store_from_env,
)


logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).with_name("static")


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
    events: list[str] = Field(default_factory=list)
    planner_source: str = ""
    planner_error: str = ""
    need_category: str = ""
    response_strategy: str = ""
    pending_suggestion: bool = False


class RuntimeConfigResponse(BaseModel):
    agent_mode: str
    api_key_configured: bool
    base_url: str
    model: str
    active_sessions: int


def _vehicle_patch(payload: VehicleStatePayload | None) -> dict:
    return {} if payload is None else payload.model_dump(exclude_none=True)


def _chat_response(session_id: str, result: GraphRunResult) -> ChatResponse:
    return ChatResponse(
        session_id=session_id,
        message=result.message,
        dialogue_state=result.dialogue_state.value,
        pending_confirmation=result.pending_confirmation,
        vehicle_state=asdict(result.vehicle_state),
        events=list(result.events),
        planner_source=result.planner_source,
        planner_error=result.planner_error,
        need_category=result.need_category,
        response_strategy=result.response_strategy,
        pending_suggestion=result.pending_suggestion,
    )


def create_app(store: SessionStore | None = None) -> FastAPI:
    active_store = store

    def get_store() -> SessionStore:
        nonlocal active_store
        if active_store is None:
            active_store = build_session_store_from_env()
        return active_store

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        get_store()
        yield

    application = FastAPI(
        title="CarAgent LangGraph API",
        version="0.3.0",
        lifespan=lifespan,
    )
    application.mount(
        "/static",
        StaticFiles(directory=STATIC_DIR),
        name="static",
    )

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @application.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        session_id = get_store().resolve_session_id(request.session_id)
        try:
            result = get_store().run_turn(
                session_id,
                request.text,
                request.user_confirmed,
                _vehicle_patch(request.vehicle_state),
            )
        except SessionStoreError as exc:
            logger.exception("chat session failed")
            raise HTTPException(
                status_code=503,
                detail=exc.user_message,
            ) from exc
        return _chat_response(session_id, result)

    @application.get("/runtime/config", response_model=RuntimeConfigResponse)
    def runtime_config() -> RuntimeConfigResponse:
        return RuntimeConfigResponse(
            agent_mode=os.getenv("CAR_AGENT_AGENT_MODE", "rules").strip().lower()
            or "rules",
            api_key_configured=bool(os.getenv("OPENAI_API_KEY")),
            base_url=os.getenv("OPENAI_BASE_URL", ""),
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            active_sessions=get_store().count(),
        )

    @application.post("/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        session_id = get_store().resolve_session_id(request.session_id)

        def iter_events() -> Iterator[str]:
            yield _sse("session", {"session_id": session_id})
            try:
                for event, result in get_store().stream_turn(
                    session_id,
                    request.text,
                    request.user_confirmed,
                    _vehicle_patch(request.vehicle_state),
                ):
                    if event == "result" and result is not None:
                        yield _sse(
                            "result",
                            _chat_response(session_id, result).model_dump(),
                        )
                    else:
                        yield _sse(event, {"message": event})
            except SessionStoreError as exc:
                logger.exception("streaming chat session failed")
                yield _sse(
                    "error",
                    {"code": exc.code, "message": exc.user_message},
                )

        return StreamingResponse(
            iter_events(),
            media_type="text/event-stream",
        )

    return application


def _sse(event: str, data: dict) -> str:
    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )


app = create_app()

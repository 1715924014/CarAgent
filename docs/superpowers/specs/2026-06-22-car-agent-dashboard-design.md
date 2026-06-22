# CarAgent Dashboard Design

## Goal

Build a local browser dashboard that helps a reviewer understand and exercise the CarAgent project without reading the source first. The dashboard should run from the existing FastAPI service and call the current `/chat` and `/chat/stream` endpoints.

## Recommended Approach

Use FastAPI-hosted static files rather than a separate React/Vite application. This keeps the MVP easy to run from the existing command:

```powershell
uvicorn car_agent.api:app --host 127.0.0.1 --port 8000
```

The first screen is the actual system console, not a marketing landing page. It should show how input moves through the LangGraph pipeline, what the safety gate decided, what vehicle state changed, and what the digital human says back.

## Interface

The dashboard has four main areas:

- Architecture strip: a left-to-right flow of `input -> planner -> validation -> safety -> tool/QA -> final`, with active nodes highlighted from streamed events.
- Conversation console: example commands, text input, send button, confirm button when the backend returns `pending_confirmation`.
- Vehicle state panel: speed, gear, network availability, HVAC temperature, window percentage, media, navigation target, and alerts.
- Event timeline and response inspector: raw event names from `/chat/stream`, final message, session id, dialogue state, and current mode notes.

## Data Flow

The dashboard keeps a `session_id` from the first backend response and reuses it for follow-up turns. For normal sends, it calls `/chat` so it can update vehicle state reliably. For visual event playback, it calls `/chat/stream` using `fetch()` and parses server-sent-event chunks returned by the POST stream endpoint. The stream is used for timeline visualization; `/chat` remains the authoritative state update.

## Error Handling

If the backend is unavailable or a request fails, the page should show a short visible error in the console and keep the previous vehicle state. If a streaming request fails, the dashboard should still try the normal `/chat` call so the user can continue testing.

## Scope

This is a local comprehension and demo dashboard. It does not add authentication, persistence, model key management, real ASR/TTS, or production vehicle graphics.

## Testing

Tests should verify that:

- `GET /` returns dashboard HTML.
- Static JavaScript and CSS files are served.
- Existing `/chat` and `/chat/stream` tests continue to pass.
- Compile checks continue to pass for `src` and `tests`.

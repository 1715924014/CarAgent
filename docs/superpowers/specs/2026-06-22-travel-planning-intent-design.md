# Travel Planning Intent Design

## Goal

Improve the LangGraph car assistant so travel planning requests are answered as planning advice instead of being immediately collapsed into vehicle navigation.

Example:

```text
我想要去大理游玩，帮我规划一下路线
```

This should produce an itinerary or route-planning response, not execute `navigate_to` and not mutate `vehicle_state.navigation_target`.

## Problem

The current LLM planner only has a small set of allowed intents and tools. Because `navigate_to` is available and the prompt says route-like commands can use it, the model can map broad travel-planning language to a direct navigation command.

That is unsafe and not intelligent enough for the user experience:

- "Plan a trip" is an information task.
- "Navigate to X" is a vehicle control task.
- Vehicle control must remain local-tool gated.

## Recommended Behavior

Use a two-step interaction:

1. For route or trip planning, answer with planning guidance and ask whether the user wants to start navigation.
2. Only execute `navigate_to` after the user explicitly asks to start navigation or confirms a pending navigation suggestion.

Examples that should be travel planning:

- `我想要去大理游玩，帮我规划一下路线`
- `帮我安排一下去大理的自驾路线`
- `周末去洱海怎么玩比较好`
- `去大理沿途怎么休息比较合适`

Examples that should still navigate:

- `导航到大理`
- `带我去大理`
- `开始导航到大理`
- `现在帮我导航到刚才说的目的地`

## Architecture

Add a planning-oriented information path without weakening the vehicle-control boundary.

### Planner

Extend the planner contract so LLM and rules mode can produce an information plan for travel planning.

Preferred representation:

- intent: `online_qa`
- tool: `plan_trip`
- args:
  - `destination`
  - optional `origin`
  - optional `preferences`

This keeps trip planning in the information branch and avoids adding a new graph route.

### Tool Registry

Register `plan_trip` as an online information tool:

- category: `online_qa`
- risk: `low`
- permission: `network`
- required args: `destination`

It is not a vehicle-control tool and must not mutate vehicle state.

### Knowledge Service

Add a deterministic local response for trip planning. The current project has mock online data, so this should also be mock but useful:

- suggest main route framing
- mention rest or charging planning
- suggest 2-3 itinerary points
- end with a natural question such as whether to start navigation

No real map provider is required in this iteration.

### Follow-Up Navigation

Support follow-up confirmation in a scoped way:

- If the last response suggested navigation to a destination, store a pending navigation plan.
- If the next user input is explicit confirmation such as `开始导航`, `确认导航`, `导航过去`, execute the pending `navigate_to` plan.
- A new unrelated command clears the pending navigation suggestion.

This differs from safety confirmation: it is a conversational follow-up, not a safety-gateway authorization.

## Data Flow

```mermaid
flowchart TD
  A["User: plan trip to Dali"] --> B["Planner returns online_qa / plan_trip"]
  B --> C["Registry validates plan_trip"]
  C --> D["Graph routes to answer_information"]
  D --> E["KnowledgeService returns route plan"]
  E --> F["Runtime stores pending navigation suggestion"]
  F --> G["User: start navigation"]
  G --> H["Runtime converts suggestion to navigate_to"]
  H --> I["SafetyGateway validates vehicle control"]
  I --> J["VehicleSimulator updates navigation_target"]
```

## Error Handling

- If `plan_trip` args are invalid, return the existing safe parameter error.
- If network is unavailable, return the existing degraded online response.
- If the LLM emits `navigate_to` for obvious planning phrasing, hybrid mode should prefer a local correction or fallback behavior rather than executing navigation.

## Testing

Add focused tests:

- Trip planning phrase returns planning advice and does not update `navigation_target`.
- Explicit navigation phrase still updates `navigation_target`.
- Follow-up `开始导航` after a trip plan navigates to the suggested destination.
- New unrelated command clears the pending navigation suggestion.
- LLM fake planner producing `plan_trip` routes through the information branch.
- LLM fake planner producing `navigate_to` for `帮我规划路线` is corrected or safely handled as planning.

## Out Of Scope

- Real map provider integration.
- Real-time traffic.
- Multi-city route optimization.
- Persisting travel plans across process restart.

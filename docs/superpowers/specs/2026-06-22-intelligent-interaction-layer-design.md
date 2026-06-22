# Intelligent Interaction Layer Design

## Goal

Upgrade CarAgent from a command parser into a more capable in-car intelligent assistant.

The assistant should understand the user's real need before deciding whether to answer, ask a clarifying question, make a plan, or execute a vehicle tool. Vehicle control remains local-tool gated and safety-gateway protected.

## Problem

The current system is centered on `ToolPlan`. That works for direct commands such as:

```text
把空调调到 24 度
导航到大理
打开副驾车窗一点
```

But it is weak for broader user needs:

```text
我想要去大理游玩，帮我规划一下路线
车里有点闷
我有点困，帮我提提神
周末想出去玩，给我推荐一下
一路上帮我安排下充电和休息
```

These are not all direct vehicle-control commands. Some are planning, comfort optimization, recommendations, or multi-step tasks. Mapping them directly to a single tool call creates shallow and sometimes wrong behavior.

## Design Summary

Add a new interaction layer before tool execution:

1. Understand the user need.
2. Decide the response strategy.
3. Produce either a user-facing answer, a clarification question, or a safe `ToolPlan`.
4. Validate every executable tool plan through `ToolRegistry` and `SafetyGateway`.

This layer can be powered by rules, LLM, or hybrid mode. Rules remain the default fallback.

## New Concepts

### UserNeed

`UserNeed` represents the assistant's interpretation of what the user wants.

Fields:

- `category`: one of:
  - `direct_control`
  - `vehicle_query`
  - `information`
  - `trip_planning`
  - `comfort`
  - `recommendation`
  - `multi_step`
  - `chat`
  - `ambiguous`
- `summary`: short natural-language interpretation.
- `slots`: structured details such as destination, temperature, media style, route preference, or comfort symptom.
- `confidence`: `low`, `medium`, or `high`.
- `needs_clarification`: boolean.
- `clarification_question`: optional user-facing question.

### ResponseStrategy

`ResponseStrategy` determines what the graph should do next.

Values:

- `answer_only`: answer without vehicle mutation.
- `ask_clarification`: ask a question and wait.
- `suggest_then_offer_action`: give advice and offer an executable next step.
- `execute_tool`: generate and validate a `ToolPlan`.
- `compound`: perform a bounded sequence of answer and suggested next action.

### PendingSuggestion

`PendingSuggestion` stores a safe conversational follow-up that is not yet authorized or executed.

Example:

- User: `我想去大理游玩，帮我规划路线`
- Assistant: gives trip plan and asks whether to start navigation.
- Pending suggestion: `navigate_to(destination="大理")`
- User: `开始导航`
- Assistant: converts the pending suggestion into a normal `ToolPlan`, then validates it through `SafetyGateway`.

This is separate from safety confirmation. A pending suggestion is a conversational next step; it does not bypass safety.

## Behavior Rules

### Direct Vehicle Control

Explicit commands can execute tools after validation:

- `导航到大理`
- `把空调调到 24 度`
- `打开副驾车窗一点`
- `播放周杰伦的歌`

### Planning And Recommendation

Planning requests should answer first and offer action second:

- `我想去大理游玩，帮我规划一下路线`
- `周末想出去玩，推荐一下`
- `一路上帮我安排充电和休息`

These should not immediately mutate `vehicle_state`.

### Comfort Needs

Comfort phrases should infer likely actions but avoid over-executing when ambiguous:

- `有点冷`: suggest or lightly adjust HVAC if confidence is high and local policy allows.
- `车里有点闷`: suggest ventilation and ask whether to open passenger window or increase fan.
- `我有点困`: suggest rest, ventilation, music, or nearby service area; avoid unsafe automation.

### Ambiguous Requests

If the system cannot safely infer the desired action, ask a short clarification question instead of choosing a tool.

Example:

```text
你想让我帮你规划路线，还是现在直接开始导航？
```

### Follow-Up Actions

When the assistant offers a next step, the next user turn can accept it:

- `开始导航`
- `就按这个来`
- `确认`
- `导航过去`

The runtime should only apply this to the latest pending suggestion. New unrelated requests clear the pending suggestion.

## Architecture

### Planner Layer

Split the current planning responsibility into two phases:

1. `NeedAnalyzer`
   - Input: user text and current session context.
   - Output: `UserNeed`.
2. `ActionPlanner`
   - Input: `UserNeed`, vehicle state, pending suggestion.
   - Output: `ResponseStrategy`, optional message, optional `ToolPlan`, optional `PendingSuggestion`.

Rules mode can implement both with deterministic patterns. LLM mode can produce structured JSON. Hybrid mode can use LLM first, then validate or fall back to rules.

### LangGraph Runtime

Add nodes before current tool validation:

- `analyze_need`
- `choose_strategy`
- `resolve_pending_suggestion`
- `generate_response_or_plan`

Keep existing safety nodes:

- `validate_plan`
- `safety_gate`
- `execute_vehicle_tool`

The safety path remains mandatory for every vehicle-control tool.

### Information Tools

Add information tools for non-mutating tasks:

- `plan_trip`
- `recommend_destination`
- `recommend_comfort_action`

These tools return advice and may create a pending suggestion. They do not mutate vehicle state.

## Data Flow

```mermaid
flowchart TD
  A["User input"] --> B["Analyze user need"]
  B --> C["Choose response strategy"]
  C --> D{"Strategy"}
  D -->|answer_only| E["Answer information"]
  D -->|ask_clarification| F["Ask clarification"]
  D -->|suggest_then_offer_action| G["Answer and store PendingSuggestion"]
  D -->|execute_tool| H["Generate ToolPlan"]
  G --> I["Final response"]
  F --> I
  E --> I
  H --> J["ToolRegistry validation"]
  J --> K["SafetyGateway"]
  K --> L["Execute vehicle tool"]
  L --> I
```

## LLM Guardrails

LLM output must be structured. It may propose:

- a `UserNeed`
- a response strategy
- a candidate `ToolPlan`
- a candidate pending suggestion

It must not directly execute tools. All candidate tool plans still pass:

1. enum parsing
2. `ToolRegistry.validate()`
3. `SafetyGateway.decide()`

If the LLM produces an unsafe or over-eager plan, hybrid mode falls back to rules or converts it into clarification/advice.

## Initial Scenarios

Implement the first pass around these scenario families:

- Trip planning:
  - `我想要去大理游玩，帮我规划一下路线`
  - answer plan, do not navigate immediately
  - follow-up `开始导航` navigates to 大理
- Comfort:
  - `车里有点闷`
  - suggest ventilation and ask before opening the window
  - follow-up confirmation executes safe ventilation action
- Fatigue:
  - `我有点困`
  - suggest stopping/resting and refreshing options
  - do not perform unsafe driving-related automation
- Direct command:
  - `导航到大理`
  - still navigates directly
  - `把空调调到 24 度` still works

## Testing

Add tests for:

- `UserNeed` model serialization and validation.
- Rules analyzer classifies direct control, trip planning, comfort, fatigue, and ambiguous text.
- Trip planning returns advice and does not change `navigation_target`.
- Follow-up navigation after trip planning updates `navigation_target`.
- Comfort request asks or suggests instead of blindly executing an unsafe tool.
- New unrelated command clears pending suggestions.
- Existing direct command tests still pass.
- Fake LLM returning over-eager `navigate_to` for planning text is corrected or safely downgraded.
- API response exposes need category and strategy for debugging without leaking secrets.

## API And Dashboard

Extend `/chat` response with diagnostic fields:

- `need_category`
- `response_strategy`
- `pending_suggestion`

The dashboard can display these in the inspector panel so product testing can see why the assistant chose to answer, ask, suggest, or execute.

## Out Of Scope

- Real map provider integration.
- Real route optimization.
- Real fatigue detection sensors.
- Persistent long-term memory.
- Fully autonomous compound task execution.

## Success Criteria

- Broad user requests feel advisory and helpful instead of being forced into a tool.
- Direct vehicle commands remain fast and reliable.
- No vehicle state mutation happens without a validated local tool plan.
- Hybrid LLM behavior is observable and safely corrected when it over-executes.

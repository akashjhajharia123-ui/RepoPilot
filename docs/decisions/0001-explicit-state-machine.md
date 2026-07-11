# ADR 0001: Explicit state machine over an implicit autonomous loop

## Status
Accepted

## Context
Agentic systems are often built as an opaque `while not done: llm.step()`
loop. That makes behavior hard to audit, hard to bound, and hard to test:
you cannot assert "the agent will never propose a second patch after a
successful validation" without inspecting every code path that could call
the model again.

## Decision
RepoPilot models the run as a typed `RunState` enum (`app/agents/state_machine.py`)
with an explicit adjacency table of allowed transitions. Every transition is
validated against that table, persisted as a `RunEvent` with a sequence
number, and drives the orchestrator (`app/services/agent_run_service.py`)
rather than being incidental logging on top of free-form control flow.

## Consequences
- Illegal transitions (e.g. jumping straight from `RECEIVED` to `SUCCEEDED`)
  raise `InvalidTransitionError` instead of silently happening.
- The full history of a run is reconstructable from `RunEvent` rows alone,
  which is what the frontend's run timeline renders.
- Adding a new state requires touching the adjacency table, which forces a
  conscious decision about what can precede/follow it.
- Cost: more boilerplate than a bare loop. We accept that cost because
  auditability was a stated product requirement, not a nice-to-have.

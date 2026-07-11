"""Explicit, typed, auditable agent state machine.

RepoPilot deliberately avoids an opaque "agent loop" — every transition is
named, validated against an explicit adjacency table, and persisted as a
RunEvent before the next state begins. See docs/decisions/0001-explicit-state-machine.md.
"""
from __future__ import annotations

from enum import StrEnum


class RunState(StrEnum):
    RECEIVED = "RECEIVED"
    SNAPSHOT_READY = "SNAPSHOT_READY"
    INDEX_READY = "INDEX_READY"
    ISSUE_ANALYZED = "ISSUE_ANALYZED"
    CONTEXT_RETRIEVED = "CONTEXT_RETRIEVED"
    PLAN_CREATED = "PLAN_CREATED"
    PATCH_PROPOSED = "PATCH_PROPOSED"
    PATCH_APPLIED_IN_SANDBOX = "PATCH_APPLIED_IN_SANDBOX"
    VALIDATING = "VALIDATING"
    REVISING = "REVISING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


TERMINAL_STATES = {RunState.SUCCEEDED, RunState.FAILED, RunState.NEEDS_REVIEW}

_ALLOWED_TRANSITIONS: dict[RunState, set[RunState]] = {
    RunState.RECEIVED: {RunState.SNAPSHOT_READY, RunState.FAILED},
    RunState.SNAPSHOT_READY: {RunState.INDEX_READY, RunState.FAILED},
    RunState.INDEX_READY: {RunState.ISSUE_ANALYZED, RunState.FAILED},
    RunState.ISSUE_ANALYZED: {RunState.CONTEXT_RETRIEVED, RunState.FAILED},
    RunState.CONTEXT_RETRIEVED: {RunState.PLAN_CREATED, RunState.FAILED},
    RunState.PLAN_CREATED: {RunState.PATCH_PROPOSED, RunState.FAILED},
    RunState.PATCH_PROPOSED: {RunState.PATCH_APPLIED_IN_SANDBOX, RunState.FAILED, RunState.NEEDS_REVIEW},
    RunState.PATCH_APPLIED_IN_SANDBOX: {RunState.VALIDATING, RunState.FAILED},
    RunState.VALIDATING: {RunState.SUCCEEDED, RunState.REVISING, RunState.FAILED, RunState.NEEDS_REVIEW},
    RunState.REVISING: {RunState.PATCH_PROPOSED, RunState.NEEDS_REVIEW, RunState.FAILED},
    RunState.SUCCEEDED: set(),
    RunState.FAILED: set(),
    RunState.NEEDS_REVIEW: set(),
}


class InvalidTransitionError(ValueError):
    pass


def validate_transition(current: RunState, target: RunState) -> None:
    allowed = _ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise InvalidTransitionError(f"cannot transition from {current} to {target}")

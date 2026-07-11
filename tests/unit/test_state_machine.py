import pytest

from app.agents.state_machine import InvalidTransitionError, RunState, validate_transition


def test_valid_transition_allowed():
    validate_transition(RunState.RECEIVED, RunState.SNAPSHOT_READY)
    validate_transition(RunState.VALIDATING, RunState.SUCCEEDED)


def test_invalid_transition_rejected():
    with pytest.raises(InvalidTransitionError):
        validate_transition(RunState.RECEIVED, RunState.SUCCEEDED)


def test_terminal_states_have_no_outgoing_transitions():
    for terminal in (RunState.SUCCEEDED, RunState.FAILED, RunState.NEEDS_REVIEW):
        with pytest.raises(InvalidTransitionError):
            validate_transition(terminal, RunState.RECEIVED)

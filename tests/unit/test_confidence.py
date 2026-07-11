from app.agents.confidence import compute_confidence


def test_confidence_low_when_validation_skipped():
    result = compute_confidence(
        retrieval_hit_count=3, patch_applied=True, targeted_tests_passed=None,
        full_validation_passed=False, lint_passed=None, iterations_used=1,
        max_iterations=3, unresolved_failures=0, had_existing_tests=False,
        validation_skipped=True,
    )
    assert result.label == "LOW"


def test_confidence_high_requires_full_validation_pass():
    result = compute_confidence(
        retrieval_hit_count=5, patch_applied=True, targeted_tests_passed=True,
        full_validation_passed=True, lint_passed=True, iterations_used=1,
        max_iterations=3, unresolved_failures=0, had_existing_tests=True,
        validation_skipped=False,
    )
    assert result.label == "HIGH"


def test_confidence_penalized_by_more_iterations():
    fast = compute_confidence(
        retrieval_hit_count=5, patch_applied=True, targeted_tests_passed=True,
        full_validation_passed=True, lint_passed=True, iterations_used=1,
        max_iterations=3, unresolved_failures=0, had_existing_tests=True,
        validation_skipped=False,
    )
    slow = compute_confidence(
        retrieval_hit_count=5, patch_applied=True, targeted_tests_passed=True,
        full_validation_passed=True, lint_passed=True, iterations_used=3,
        max_iterations=3, unresolved_failures=0, had_existing_tests=True,
        validation_skipped=False,
    )
    assert slow.score < fast.score


def test_confidence_model_self_report_never_used():
    # Confidence never accepts an LLM-provided number directly; it is only
    # computed from execution signals passed as explicit typed arguments.
    import inspect

    sig = inspect.signature(compute_confidence)
    assert "llm_confidence" not in sig.parameters
    assert "model_reported_score" not in sig.parameters

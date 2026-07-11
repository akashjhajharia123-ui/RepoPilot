"""Evidence-based confidence heuristic.

The model is never asked for a bare self-reported confidence number. Instead
a documented formula combines objective execution signals. Weights below are
a documented, tunable design choice — not a black box.
"""
from __future__ import annotations

from app.schemas.agent import ConfidenceLabel, ConfidenceResult


def compute_confidence(
    *,
    retrieval_hit_count: int,
    patch_applied: bool,
    targeted_tests_passed: bool | None,
    full_validation_passed: bool,
    lint_passed: bool | None,
    iterations_used: int,
    max_iterations: int,
    unresolved_failures: int,
    had_existing_tests: bool,
    validation_skipped: bool,
) -> ConfidenceResult:
    score = 0.0
    factors: list[str] = []

    if validation_skipped:
        factors.append("validation was skipped: confidence capped at LOW")
        return ConfidenceResult(label="LOW", score=0.05, contributing_factors=factors)

    if retrieval_hit_count > 0:
        score += 0.10
        factors.append(f"retrieval found {retrieval_hit_count} relevant chunk(s) (+0.10)")
    else:
        factors.append("no retrieval hits (no bonus)")

    if patch_applied:
        score += 0.15
        factors.append("patch applied cleanly in sandbox (+0.15)")
    else:
        factors.append("patch failed to apply (no bonus)")

    if not had_existing_tests:
        factors.append("project has no detected test suite: caps maximum achievable confidence")
    else:
        if targeted_tests_passed:
            score += 0.20
            factors.append("targeted validation passed (+0.20)")
        if full_validation_passed:
            score += 0.35
            factors.append("full validation suite passed (+0.35)")

    if lint_passed:
        score += 0.10
        factors.append("lint/type-check passed (+0.10)")

    iteration_ratio = iterations_used / max(1, max_iterations)
    penalty = 0.10 * iteration_ratio
    score -= penalty
    factors.append(f"iteration penalty for {iterations_used}/{max_iterations} iterations used (-{penalty:.2f})")

    if unresolved_failures > 0:
        score -= 0.15
        factors.append(f"{unresolved_failures} unresolved validation failure(s) (-0.15)")

    score = max(0.0, min(1.0, score))

    label: ConfidenceLabel
    if not had_existing_tests or not full_validation_passed:
        label = "LOW" if score < 0.35 else "MEDIUM"
    else:
        label = "HIGH" if score >= 0.65 else "MEDIUM" if score >= 0.35 else "LOW"

    return ConfidenceResult(label=label, score=round(score, 3), contributing_factors=factors)

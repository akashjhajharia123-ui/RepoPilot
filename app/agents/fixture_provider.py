"""FixturePatchProvider — an evaluation-only oracle provider.

This is NOT a general AI capability. It performs issue analysis and planning
using the same deterministic heuristics as `FakeDeterministicProvider`, but
`propose_patch` returns the pre-authored `expected_patch.diff` for the
specific eval fixture task it was constructed with. This lets the evaluation
harness exercise the real apply -> validate -> evidence pipeline end-to-end
without requiring a paid LLM, while being completely transparent that the
patch content is fixture-supplied, not model-generated. It must never be
selected as the default provider for real user issues (LLM_PROVIDER=fake
uses FakeDeterministicProvider instead, which honestly refuses to fabricate
a patch).
"""
from __future__ import annotations

from app.agents.llm_provider import FakeDeterministicProvider
from app.schemas.agent import PatchProposal, RepairPlan


class FixturePatchProvider(FakeDeterministicProvider):
    name = "fixture_oracle"
    model_name = "fixture-oracle-v1"

    def __init__(self, expected_diff: str, expected_files: list[str]) -> None:
        self._expected_diff = expected_diff
        self._expected_files = expected_files

    def propose_patch(
        self, *, plan: RepairPlan, context_files: dict[str, str], failure_feedback: str | None
    ) -> PatchProposal:
        return PatchProposal(
            unified_diff=self._expected_diff,
            explanation=(
                "Fixture-oracle provider: returning the pre-authored known-good patch "
                "for this evaluation task so the apply/validate pipeline can be "
                "exercised end-to-end without a paid LLM."
            ),
            assumptions=["Patch content is fixture-supplied, not model-generated."],
            touched_files=self._expected_files,
            risk_level="LOW",
        )

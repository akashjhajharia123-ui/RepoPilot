"""LLM provider abstraction.

`FakeDeterministicProvider` is the default. It produces structurally valid,
deterministic IssueAnalysis / RepairPlan / PatchProposal objects using
simple heuristics over the issue text and retrieved context — no network
call, no API key. It exists so RepoPilot is demonstrable and testable without
paid credentials, and it is always labeled "Demo Provider" in run metadata.

`AnthropicProvider` is a real, network-backed provider used when
LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY is set. It is never faked: if
the API key is missing, constructing it raises immediately rather than
silently falling back.
"""
from __future__ import annotations

import json
import re
from typing import Protocol

from app.core.config import settings
from app.schemas.agent import IssueAnalysis, PatchProposal, RepairPlan


class LLMProvider(Protocol):
    name: str
    model_name: str

    def analyze_issue(self, *, title: str, description: str, context_summary: str) -> IssueAnalysis: ...

    def create_plan(self, *, analysis: IssueAnalysis, context_summary: str) -> RepairPlan: ...

    def propose_patch(
        self, *, plan: RepairPlan, context_files: dict[str, str], failure_feedback: str | None
    ) -> PatchProposal: ...


class FakeDeterministicProvider:
    """Demo Provider — deterministic, offline, clearly not general AI capability."""

    name = "fake"
    model_name = "fake-deterministic-v1"

    def analyze_issue(self, *, title: str, description: str, context_summary: str) -> IssueAnalysis:
        text = f"{title} {description}"
        identifiers = sorted(set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", text)))
        components = sorted({tok for tok in identifiers if tok.lower() in text.lower() and len(tok) > 4})[:5]
        return IssueAnalysis(
            summary=f"Deterministic analysis of reported issue: {title.strip()[:200]}",
            suspected_components=components,
            extracted_identifiers=identifiers[:10],
            uncertainty="Demo provider uses lexical heuristics only; no semantic reasoning.",
            initial_hypotheses=[f"The bug relates to: {title.strip()[:120]}"],
        )

    def create_plan(self, *, analysis: IssueAnalysis, context_summary: str) -> RepairPlan:
        return RepairPlan(
            hypothesis=analysis.initial_hypotheses[0] if analysis.initial_hypotheses else "unknown",
            files_to_inspect=analysis.suspected_components[:5],
            intended_changes="Apply the minimal fix identified by the demo fixture task, if any.",
            validation_strategy="Run the project's detected test command and inspect the exit code.",
            risks=["Demo provider cannot generalize beyond the seeded fixture task."],
        )

    def propose_patch(
        self, *, plan: RepairPlan, context_files: dict[str, str], failure_feedback: str | None
    ) -> PatchProposal:
        # The demo provider does not perform general code synthesis. For fixture
        # tasks, `evals/tasks/*/expected_patch.diff` supplies the deterministic
        # patch; outside of that harness this returns an honest no-op proposal.
        return PatchProposal(
            unified_diff="",
            explanation=(
                "The demo provider does not synthesize novel patches outside the "
                "evaluation fixtures. Configure LLM_PROVIDER=anthropic with a real "
                "API key to enable general patch generation."
            ),
            assumptions=["No real LLM provider configured."],
            touched_files=[],
            risk_level="LOW",
        )


class AnthropicProvider:
    """Real provider backed by the Anthropic Messages API."""

    name = "anthropic"

    def __init__(self) -> None:
        if not settings.llm_api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Refusing to silently fall back to the "
                "demo provider — set LLM_PROVIDER=fake explicitly for demo mode."
            )
        import anthropic

        self._client = anthropic.Anthropic(api_key=settings.llm_api_key)
        self.model_name = settings.llm_model

    def _call_json(self, system: str, user: str) -> dict:
        response = self._client.messages.create(
            model=self.model_name,
            max_tokens=2000,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        cleaned = re.sub(r"^```json|```$", "", text.strip(), flags=re.MULTILINE).strip()
        return json.loads(cleaned)

    def analyze_issue(self, *, title: str, description: str, context_summary: str) -> IssueAnalysis:
        data = self._call_json(
            "Respond ONLY with JSON matching the IssueAnalysis schema: "
            "summary, suspected_components, extracted_identifiers, uncertainty, initial_hypotheses.",
            f"Issue title: {title}\nDescription: {description}\nRepository context:\n{context_summary}",
        )
        return IssueAnalysis.model_validate(data)

    def create_plan(self, *, analysis: IssueAnalysis, context_summary: str) -> RepairPlan:
        data = self._call_json(
            "Respond ONLY with JSON matching RepairPlan: hypothesis, files_to_inspect, "
            "intended_changes, validation_strategy, risks.",
            f"Analysis: {analysis.model_dump_json()}\nContext:\n{context_summary}",
        )
        return RepairPlan.model_validate(data)

    def propose_patch(
        self, *, plan: RepairPlan, context_files: dict[str, str], failure_feedback: str | None
    ) -> PatchProposal:
        files_blob = "\n\n".join(f"--- {p} ---\n{c}" for p, c in context_files.items())
        feedback = f"\nPrevious validation failure:\n{failure_feedback}" if failure_feedback else ""
        data = self._call_json(
            "Respond ONLY with JSON matching PatchProposal: unified_diff (valid unified diff "
            "format with --- and +++ headers), explanation, assumptions, touched_files, risk_level.",
            f"Plan: {plan.model_dump_json()}\nFiles:\n{files_blob}{feedback}",
        )
        return PatchProposal.model_validate(data)


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider == "fake":
        return FakeDeterministicProvider()
    if settings.llm_provider == "anthropic":
        return AnthropicProvider()
    raise NotImplementedError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")

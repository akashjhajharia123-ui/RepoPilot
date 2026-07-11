"""Typed structured objects produced by the agent workflow (Pydantic v2)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]
ConfidenceLabel = Literal["LOW", "MEDIUM", "HIGH"]


class IssueAnalysis(BaseModel):
    summary: str
    suspected_components: list[str] = Field(default_factory=list)
    extracted_identifiers: list[str] = Field(default_factory=list)
    uncertainty: str = ""
    initial_hypotheses: list[str] = Field(default_factory=list)


class RepairPlan(BaseModel):
    hypothesis: str
    files_to_inspect: list[str] = Field(default_factory=list)
    intended_changes: str
    validation_strategy: str
    risks: list[str] = Field(default_factory=list)


class PatchProposal(BaseModel):
    unified_diff: str
    explanation: str
    assumptions: list[str] = Field(default_factory=list)
    touched_files: list[str] = Field(default_factory=list)
    risk_level: RiskLevel = "MEDIUM"


class ValidationAssessment(BaseModel):
    passed: bool
    evidence_summary: str
    failed_commands: list[str] = Field(default_factory=list)
    likely_cause: str | None = None
    should_retry: bool = False


class ConfidenceResult(BaseModel):
    label: ConfidenceLabel
    score: float
    contributing_factors: list[str]


class FinalRunResult(BaseModel):
    status: Literal["SUCCEEDED", "FAILED", "NEEDS_REVIEW"]
    summary: str
    diff: str | None = None
    evidence: list[dict] = Field(default_factory=list)
    confidence: ConfidenceResult
    unresolved_risks: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

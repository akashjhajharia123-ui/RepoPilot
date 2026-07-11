"""Agent run orchestrator: the explicit state machine driving one issue
through analysis, retrieval, planning, patch proposal, sandboxed validation,
and bounded revision, persisting every transition as a RunEvent.
"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.agents.confidence import compute_confidence
from app.agents.llm_provider import LLMProvider, get_llm_provider
from app.agents.state_machine import RunState, validate_transition
from app.core.config import settings
from app.models import (
    AgentRun,
    Issue,
    PatchCandidate,
    RetrievalEvidence,
    RunEvent,
    ValidationRun,
)
from app.sandbox.command_policy import CommandPolicyError, validate_command
from app.sandbox.patch_apply import apply_patch_in_workspace
from app.sandbox.project_detection import detect_validation_commands
from app.sandbox.runner import SandboxRunner, get_sandbox_runner
from app.schemas.agent import FinalRunResult, PatchProposal, ValidationAssessment
from app.services.context_service import build_issue_query, expand_with_imports, retrieve_context


class AgentRunOrchestrator:
    def __init__(
        self,
        db: Session,
        *,
        llm_provider: LLMProvider | None = None,
        sandbox_runner: SandboxRunner | None = None,
    ) -> None:
        self.db = db
        self.llm = llm_provider or get_llm_provider()
        self.sandbox = sandbox_runner or get_sandbox_runner()
        self._seq = 0

    def _emit(self, run: AgentRun, state: RunState, event_type: str, payload: dict) -> None:
        self._seq += 1
        self.db.add(
            RunEvent(
                run_id=run.id,
                sequence_number=self._seq,
                event_type=event_type,
                state=state.value,
                payload=payload,
            )
        )
        run.current_state = state.value
        self.db.commit()

    def _transition(self, run: AgentRun, target: RunState, event_type: str, payload: dict) -> None:
        current = RunState(run.current_state)
        validate_transition(current, target)
        self._emit(run, target, event_type, payload)

    def run(self, issue: Issue) -> AgentRun:
        run = AgentRun(
            issue_id=issue.id,
            status=RunState.RECEIVED.value,
            current_state=RunState.RECEIVED.value,
            provider=self.llm.name,
            model_name=self.llm.model_name,
        )
        self.db.add(run)
        self.db.commit()
        self._emit(run, RunState.RECEIVED, "run_received", {"issue_id": issue.id})

        try:
            snapshot = issue.snapshot
            self._transition(run, RunState.SNAPSHOT_READY, "snapshot_checked", {"snapshot_id": snapshot.id})
            self._transition(
                run, RunState.INDEX_READY, "index_checked", {"file_count": snapshot.file_count}
            )

            analysis = self.llm.analyze_issue(
                title=issue.title, description=issue.description, context_summary=""
            )
            self._transition(
                run, RunState.ISSUE_ANALYZED, "issue_analyzed", analysis.model_dump()
            )

            query = build_issue_query(issue.title, issue.description)
            retrieved = retrieve_context(self.db, snapshot.id, query)
            expanded_files = expand_with_imports(self.db, snapshot.id, retrieved)
            for item in retrieved:
                self.db.add(
                    RetrievalEvidence(
                        run_id=run.id,
                        path=item.chunk.document.path if item.chunk.document else "unknown",
                        start_line=item.chunk.start_line,
                        end_line=item.chunk.end_line,
                        score=item.fused_score,
                        retrieval_method="hybrid",
                        reason=item.reason,
                    )
                )
            self.db.commit()
            self._transition(
                run,
                RunState.CONTEXT_RETRIEVED,
                "context_retrieved",
                {"hit_count": len(retrieved), "expanded_files": expanded_files},
            )

            context_summary = "\n".join(
                f"{r.chunk.document.path}:{r.chunk.start_line}-{r.chunk.end_line} ({r.reason})"
                for r in retrieved
                if r.chunk.document
            )
            plan = self.llm.create_plan(analysis=analysis, context_summary=context_summary)
            self._transition(run, RunState.PLAN_CREATED, "plan_created", plan.model_dump())

            context_files = self._load_context_files(snapshot.snapshot_path, retrieved, expanded_files)

            final_result = self._propose_and_validate_loop(
                run, plan, context_files, snapshot.snapshot_path, retrieved, had_existing_tests=None
            )
            run.result_json = final_result.model_dump()
            run.status = final_result.status
            run.finished_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
            self.db.commit()
            return run

        except Exception as exc:  # noqa: BLE001 - top-level run boundary; always recorded as evidence
            self._emit(run, RunState.FAILED, "run_error", {"error": str(exc)})
            final_result = FinalRunResult(
                status="FAILED",
                summary=f"Run failed with an unhandled error: {exc}",
                confidence=compute_confidence(
                    retrieval_hit_count=0,
                    patch_applied=False,
                    targeted_tests_passed=None,
                    full_validation_passed=False,
                    lint_passed=None,
                    iterations_used=0,
                    max_iterations=settings.max_agent_iterations,
                    unresolved_failures=1,
                    had_existing_tests=False,
                    validation_skipped=True,
                ),
                unresolved_risks=[str(exc)],
                limitations=["Run terminated before validation evidence could be collected."],
            )
            run.status = "FAILED"
            run.result_json = final_result.model_dump()
            self.db.commit()
            return run

    def _load_context_files(self, snapshot_path: str, retrieved, expanded_files: list[str]) -> dict[str, str]:
        root = Path(snapshot_path)
        paths = {r.chunk.document.path for r in retrieved if r.chunk.document} | set(expanded_files)
        files: dict[str, str] = {}
        for rel in paths:
            try:
                files[rel] = (root / rel).read_text(errors="ignore")
            except OSError:
                continue
        return files

    def _propose_and_validate_loop(
        self, run: AgentRun, plan, context_files, snapshot_path, retrieved, *, had_existing_tests
    ) -> FinalRunResult:
        failure_feedback: str | None = None
        iteration = 0
        last_validation_summary = "validation was never reached"
        unresolved_failures = 0
        targeted_passed = None
        full_passed = False
        lint_passed = None
        patch_applied_any = False
        workspace_dir: Path | None = None
        diff_text = ""
        detected_commands = detect_validation_commands(Path(snapshot_path))
        had_existing_tests = len(detected_commands) > 0

        while iteration < settings.max_agent_iterations:
            iteration += 1
            run.iteration_count = iteration
            self.db.commit()
            proposal: PatchProposal = self.llm.propose_patch(
                plan=plan, context_files=context_files, failure_feedback=failure_feedback
            )
            patch_candidate = PatchCandidate(
                run_id=run.id,
                iteration=iteration,
                diff=proposal.unified_diff,
                explanation=proposal.explanation,
                risk_level=proposal.risk_level,
            )
            self.db.add(patch_candidate)
            self.db.commit()
            self._transition(run, RunState.PATCH_PROPOSED, "patch_proposed", {"iteration": iteration})
            diff_text = proposal.unified_diff

            if not proposal.unified_diff.strip():
                unresolved_failures += 1
                last_validation_summary = proposal.explanation
                self._emit(run, RunState.NEEDS_REVIEW, "no_patch_generated", {"iteration": iteration})
                return self._final_result(
                    "NEEDS_REVIEW",
                    summary="No patch was generated. " + proposal.explanation,
                    diff=None,
                    retrieved=retrieved,
                    patch_applied=False,
                    targeted_passed=None,
                    full_passed=False,
                    lint_passed=None,
                    iterations=iteration,
                    unresolved=unresolved_failures,
                    had_existing_tests=had_existing_tests,
                    validation_skipped=True,
                    limitations=[proposal.explanation],
                )

            workspace_id = str(uuid.uuid4())
            workspace_dir = settings.ensure_storage() / "workspaces" / workspace_id
            self.sandbox.prepare_workspace(Path(snapshot_path), workspace_dir)

            apply_result = apply_patch_in_workspace(workspace_dir, proposal.unified_diff)
            if not apply_result.applied:
                unresolved_failures += 1
                failure_feedback = f"patch failed to apply: {apply_result.error}"
                self._emit(
                    run, RunState.PATCH_PROPOSED, "patch_apply_failed", {"error": apply_result.error}
                )
                shutil.rmtree(workspace_dir, ignore_errors=True)
                continue

            patch_applied_any = True
            self._transition(
                run,
                RunState.PATCH_APPLIED_IN_SANDBOX,
                "patch_applied",
                {"changed_files": apply_result.changed_files},
            )

            self._transition(run, RunState.VALIDATING, "validation_started", {"iteration": iteration})
            assessment, targeted_passed, full_passed, lint_passed = self._validate(
                run, patch_candidate.id, workspace_dir, detected_commands
            )
            last_validation_summary = assessment.evidence_summary

            if assessment.passed:
                self._transition(run, RunState.SUCCEEDED, "run_succeeded", {"iteration": iteration})
                return self._final_result(
                    "SUCCEEDED",
                    summary=f"Patch validated successfully after {iteration} iteration(s).",
                    diff=diff_text,
                    retrieved=retrieved,
                    patch_applied=True,
                    targeted_passed=targeted_passed,
                    full_passed=full_passed,
                    lint_passed=lint_passed,
                    iterations=iteration,
                    unresolved=0,
                    had_existing_tests=had_existing_tests,
                    validation_skipped=not detected_commands,
                    limitations=[],
                )

            unresolved_failures += 1
            failure_feedback = assessment.evidence_summary
            if not assessment.should_retry or iteration >= settings.max_agent_iterations:
                break
            self._transition(run, RunState.REVISING, "revision_started", {"iteration": iteration})

        final_status = "FAILED" if unresolved_failures > 0 else "NEEDS_REVIEW"
        self._emit(run, RunState(final_status), "run_terminated", {"iterations": iteration})
        return self._final_result(
            final_status,
            summary=f"Validation did not pass after {iteration} iteration(s). {last_validation_summary}",
            diff=diff_text or None,
            retrieved=retrieved,
            patch_applied=patch_applied_any,
            targeted_passed=targeted_passed,
            full_passed=full_passed,
            lint_passed=lint_passed,
            iterations=iteration,
            unresolved=unresolved_failures,
            had_existing_tests=had_existing_tests,
            validation_skipped=not detected_commands,
            limitations=["Bounded revision loop exhausted without a passing validation run."],
        )

    def _validate(self, run: AgentRun, patch_candidate_id: str, workspace_dir: Path, detected_commands):
        failed_commands: list[str] = []
        targeted_passed = None
        full_passed = True
        lint_passed = None

        if not detected_commands:
            assessment = ValidationAssessment(
                passed=False,
                evidence_summary="No supported validation command could be detected for this project.",
                failed_commands=[],
                likely_cause="unsupported or unrecognized project type",
                should_retry=False,
            )
            return assessment, None, False, None

        for vc in detected_commands:
            try:
                validate_command(vc.command)
            except CommandPolicyError as exc:
                failed_commands.append(vc.command)
                self.db.add(
                    ValidationRun(
                        patch_candidate_id=patch_candidate_id,
                        command=vc.command,
                        exit_code=None,
                        timed_out=False,
                        duration_ms=0,
                        stdout_excerpt="",
                        stderr_excerpt=str(exc),
                        status="rejected_by_policy",
                    )
                )
                full_passed = False
                continue

            result = self.sandbox.run_command(workspace_dir, vc.command)
            status = "passed" if result.exit_code == 0 and not result.timed_out else "failed"
            self.db.add(
                ValidationRun(
                    patch_candidate_id=patch_candidate_id,
                    command=vc.command,
                    exit_code=result.exit_code,
                    timed_out=result.timed_out,
                    duration_ms=result.duration_ms,
                    stdout_excerpt=result.stdout_excerpt,
                    stderr_excerpt=result.stderr_excerpt,
                    status=status,
                )
            )
            if "pytest" in vc.command or "npm test" in vc.command:
                targeted_passed = status == "passed"
            if "ruff" in vc.command or "mypy" in vc.command or "lint" in vc.command or "typecheck" in vc.command:
                lint_passed = status == "passed"
            if status != "passed":
                failed_commands.append(vc.command)
                full_passed = False

        self.db.commit()
        passed = full_passed
        summary = (
            "all validation commands passed"
            if passed
            else f"failed commands: {failed_commands}"
        )
        assessment = ValidationAssessment(
            passed=passed,
            evidence_summary=summary,
            failed_commands=failed_commands,
            likely_cause=None if passed else "one or more validation commands failed; see evidence",
            should_retry=not passed,
        )
        return assessment, targeted_passed, full_passed, lint_passed

    def _final_result(
        self,
        status,
        *,
        summary,
        diff,
        retrieved,
        patch_applied,
        targeted_passed,
        full_passed,
        lint_passed,
        iterations,
        unresolved,
        had_existing_tests,
        validation_skipped,
        limitations,
    ) -> FinalRunResult:
        confidence = compute_confidence(
            retrieval_hit_count=len(retrieved),
            patch_applied=patch_applied,
            targeted_tests_passed=targeted_passed,
            full_validation_passed=full_passed and status == "SUCCEEDED",
            lint_passed=lint_passed,
            iterations_used=iterations,
            max_iterations=settings.max_agent_iterations,
            unresolved_failures=unresolved,
            had_existing_tests=had_existing_tests,
            validation_skipped=validation_skipped,
        )
        evidence = [
            {
                "path": r.chunk.document.path if r.chunk.document else "unknown",
                "start_line": r.chunk.start_line,
                "end_line": r.chunk.end_line,
                "score": r.fused_score,
                "reason": r.reason,
            }
            for r in retrieved
        ]
        return FinalRunResult(
            status=status,
            summary=summary,
            diff=diff,
            evidence=evidence,
            confidence=confidence,
            unresolved_risks=[] if status == "SUCCEEDED" else [summary],
            limitations=limitations,
        )

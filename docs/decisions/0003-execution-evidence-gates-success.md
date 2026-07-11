# ADR 0003: Execution evidence gates success, not model self-report

## Status
Accepted

## Context
It is easy — and common in demo-ware — to let an LLM claim "the tests pass"
or "confidence: 95%" and print that directly to the user. That claim is
unverifiable and has caused real production incidents in AI coding tools.

## Decision
1. `FinalRunResult.status` can only become `SUCCEEDED` after
   `ValidationAssessment.passed` is `True`, which itself is only set after
   `SandboxRunner.run_command` returns exit code 0 for every detected
   validation command (`app/services/agent_run_service.py::_validate`).
2. `ConfidenceResult` (`app/agents/confidence.py::compute_confidence`) is a
   pure function of objective signals (retrieval hits, patch-apply success,
   targeted/full validation pass, lint pass, iteration count, unresolved
   failures) — it has no `llm_confidence` parameter, so there is no code path
   by which a model's self-reported number reaches the user.
3. If no validation command can be detected for a project, confidence is
   capped at `LOW` regardless of anything else
   (`validation_skipped` short-circuit in `compute_confidence`), because
   "the patch applied" is not evidence that it fixed anything.

## Consequences
- `evals/reports/eval_report.*` tracks a `false_success_rate` metric
  specifically to catch a regression of this invariant.
- The FakeDeterministicProvider deliberately returns an empty diff rather
  than fabricating a plausible-looking patch outside the evaluation
  fixtures, because a fabricated patch that never gets execution evidence
  is a worse outcome than an honest "I don't know."

"""Evaluation metric computations. Pure functions over run results so they
are independently unit-testable without spinning up the full harness."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TaskResult:
    task_id: str
    retrieved_paths: list[str]
    expected_files: list[str]
    patch_applied: bool
    validation_passed: bool
    end_to_end_status: str
    iterations: int
    confidence_label: str
    error: str | None = None


@dataclass
class AggregateMetrics:
    task_count: int
    retrieval_hit_at_k: float
    relevant_file_recall: float
    patch_apply_rate: float
    validation_pass_rate: float
    end_to_end_resolution_rate: float
    average_iterations: float
    false_success_rate: float
    per_task: list[dict] = field(default_factory=list)


def retrieval_hit(result: TaskResult) -> bool:
    return any(p in result.retrieved_paths for p in result.expected_files)


def relevant_file_recall(result: TaskResult) -> float:
    if not result.expected_files:
        return 1.0
    hits = sum(1 for f in result.expected_files if f in result.retrieved_paths)
    return hits / len(result.expected_files)


def is_false_success(result: TaskResult) -> bool:
    """A run claiming SUCCEEDED without validation_passed evidence is a false success.
    RepoPilot's design should make this structurally impossible; this metric exists
    to catch a regression if it ever happens."""
    return result.end_to_end_status == "SUCCEEDED" and not result.validation_passed


def aggregate(results: list[TaskResult]) -> AggregateMetrics:
    n = len(results) or 1
    return AggregateMetrics(
        task_count=len(results),
        retrieval_hit_at_k=sum(retrieval_hit(r) for r in results) / n,
        relevant_file_recall=sum(relevant_file_recall(r) for r in results) / n,
        patch_apply_rate=sum(r.patch_applied for r in results) / n,
        validation_pass_rate=sum(r.validation_passed for r in results) / n,
        end_to_end_resolution_rate=sum(r.end_to_end_status == "SUCCEEDED" for r in results) / n,
        average_iterations=sum(r.iterations for r in results) / n,
        false_success_rate=sum(is_false_success(r) for r in results) / n,
        per_task=[
            {
                "task_id": r.task_id,
                "retrieval_hit": retrieval_hit(r),
                "relevant_file_recall": relevant_file_recall(r),
                "patch_applied": r.patch_applied,
                "validation_passed": r.validation_passed,
                "status": r.end_to_end_status,
                "iterations": r.iterations,
                "confidence": r.confidence_label,
                "false_success": is_false_success(r),
                "error": r.error,
            }
            for r in results
        ],
    )

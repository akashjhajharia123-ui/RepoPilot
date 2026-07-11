import { useEffect, useState } from "react";

interface PerTask {
  task_id: string;
  retrieval_hit: boolean;
  relevant_file_recall: number;
  patch_applied: boolean;
  validation_passed: boolean;
  status: string;
  iterations: number;
  confidence: string;
  false_success: boolean;
  error: string | null;
}

interface EvalReport {
  generated_at: string;
  task_count: number;
  retrieval_hit_at_k: number;
  relevant_file_recall: number;
  patch_apply_rate: number;
  validation_pass_rate: number;
  end_to_end_resolution_rate: number;
  average_iterations: number;
  false_success_rate: number;
  per_task: PerTask[];
}

export function EvalDashboard() {
  const [report, setReport] = useState<EvalReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/evals/report")
      .then((r) => {
        if (!r.ok) throw new Error(`${r.status}: run \`python scripts/run_evals.py\` first`);
        return r.json();
      })
      .then(setReport)
      .catch((e) => setError(String(e)));
  }, []);

  if (error) {
    return (
      <div>
        <h2>Evaluation dashboard</h2>
        <p className="empty-state">{error}</p>
      </div>
    );
  }
  if (!report) return <p className="empty-state">Loading…</p>;

  const metrics: [string, string][] = [
    ["Retrieval hit@k", report.retrieval_hit_at_k.toFixed(2)],
    ["Relevant-file recall", report.relevant_file_recall.toFixed(2)],
    ["Patch apply rate", report.patch_apply_rate.toFixed(2)],
    ["Validation pass rate", report.validation_pass_rate.toFixed(2)],
    ["End-to-end resolution rate", report.end_to_end_resolution_rate.toFixed(2)],
    ["Avg iterations", report.average_iterations.toFixed(2)],
    ["False success rate", report.false_success_rate.toFixed(2)],
  ];

  return (
    <div>
      <h2>Evaluation dashboard</h2>
      <p style={{ color: "var(--muted)" }}>
        Generated {new Date(report.generated_at).toLocaleString()} over {report.task_count} seeded
        fixture tasks. These numbers come from real patch application and real command execution
        — never a self-reported LLM success claim.
      </p>

      <div className="grid" style={{ gridTemplateColumns: "repeat(4, 1fr)" }}>
        {metrics.map(([label, value]) => (
          <div className="card stat" key={label}>
            <div className="value">{value}</div>
            <div className="label">{label}</div>
          </div>
        ))}
      </div>

      <div className="card">
        <h2>Per-task results</h2>
        <table>
          <thead>
            <tr>
              <th>Task</th>
              <th>Retrieval hit</th>
              <th>Recall</th>
              <th>Patch applied</th>
              <th>Validation passed</th>
              <th>Status</th>
              <th>Iterations</th>
              <th>Confidence</th>
            </tr>
          </thead>
          <tbody>
            {report.per_task.map((t) => (
              <tr key={t.task_id}>
                <td>{t.task_id}</td>
                <td>{t.retrieval_hit ? "✓" : "✗"}</td>
                <td>{t.relevant_file_recall.toFixed(2)}</td>
                <td>{t.patch_applied ? "✓" : "✗"}</td>
                <td>{t.validation_passed ? "✓" : "✗"}</td>
                <td>{t.status}</td>
                <td>{t.iterations}</td>
                <td>{t.confidence}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

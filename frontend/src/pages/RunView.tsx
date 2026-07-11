import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api/client";
import { Badge } from "../components/Badge";
import { DiffView } from "../components/DiffView";
import type { EvidenceEntry, Run, RunEvent } from "../types/api";

export function RunView() {
  const { runId } = useParams<{ runId: string }>();
  const [run, setRun] = useState<Run | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [evidence, setEvidence] = useState<EvidenceEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    let cancelled = false;

    async function poll() {
      try {
        const [r, ev, ex] = await Promise.all([
          api.getRun(runId!),
          api.getRunEvents(runId!),
          api.getRunEvidence(runId!),
        ]);
        if (cancelled) return;
        setRun(r);
        setEvents(ev);
        setEvidence(ex);
      } catch (e) {
        if (!cancelled) setError(String(e));
      }
    }

    poll();
    return () => {
      cancelled = true;
    };
  }, [runId]);

  if (error) return <p className="error-state">{error}</p>;
  if (!run) return <p className="empty-state">Loading run…</p>;

  const result = run.result_json;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <h2>Run {run.id.slice(0, 8)}</h2>
        <Badge status={run.status} />
      </div>
      <p style={{ color: "var(--muted)" }}>
        Provider: {run.provider} ({run.model_name}) &middot; Iterations: {run.iteration_count}
      </p>

      {result && (
        <div className="card">
          <h2>Summary</h2>
          <p>{result.summary}</p>
          <p>
            Confidence: <Badge status={result.confidence.label} /> ({result.confidence.score.toFixed(2)})
          </p>
          <ul style={{ fontSize: 13, color: "var(--muted)" }}>
            {result.confidence.contributing_factors.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
          {result.limitations.length > 0 && (
            <>
              <h2>Limitations</h2>
              <ul>
                {result.limitations.map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}

      <div className="card">
        <h2>Diff</h2>
        <DiffView diff={result?.diff ?? null} />
      </div>

      <div className="card">
        <h2>Retrieved context (evidence)</h2>
        {evidence.length === 0 && <p className="empty-state">No retrieval evidence recorded.</p>}
        {evidence.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>Path</th>
                <th>Lines</th>
                <th>Score</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {evidence.map((e, i) => (
                <tr key={i}>
                  <td>{e.path}</td>
                  <td>
                    {e.start_line}–{e.end_line}
                  </td>
                  <td>{e.score.toFixed(3)}</td>
                  <td>{e.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h2>State timeline</h2>
        {events.map((ev) => (
          <div className="timeline-item" key={ev.sequence_number}>
            <div className="timeline-dot" />
            <div>
              <strong>{ev.state}</strong>{" "}
              <span style={{ color: "var(--muted)" }}>({ev.event_type})</span>
              <div style={{ fontSize: 12, color: "var(--muted)" }}>
                {new Date(ev.created_at).toLocaleTimeString()}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

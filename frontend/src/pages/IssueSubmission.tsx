import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";

export function IssueSubmission() {
  const [params] = useSearchParams();
  const [snapshotId, setSnapshotId] = useState(params.get("snapshot") ?? "");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const issue = await api.createIssue(snapshotId, title, description);
      const run = await api.createRun(issue.id);
      navigate(`/runs/${run.id}`);
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Submit an issue</h2>
      <p style={{ color: "var(--muted)" }}>
        Describe the bug in natural language. RepoPilot will analyze it, retrieve
        relevant code, propose a patch, and validate it in a disposable sandbox.
      </p>
      <div className="card" style={{ maxWidth: 560 }}>
        <form onSubmit={submit}>
          <label>Snapshot ID</label>
          <input value={snapshotId} onChange={(e) => setSnapshotId(e.target.value)} required />

          <label>Title</label>
          <input value={title} onChange={(e) => setTitle(e.target.value)} required />

          <label>Description</label>
          <textarea
            rows={6}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="The login endpoint intermittently returns 500 when the refresh token is missing."
            required
          />

          {error && <p className="error-state">{error}</p>}
          <button type="submit" disabled={busy}>
            {busy ? "Running agent…" : "Submit and run agent"}
          </button>
        </form>
      </div>
    </div>
  );
}

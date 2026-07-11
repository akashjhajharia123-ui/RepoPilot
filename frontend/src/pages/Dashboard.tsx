import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Badge } from "../components/Badge";
import type { Repository } from "../types/api";

export function Dashboard() {
  const [repos, setRepos] = useState<Repository[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listRepositories().then(setRepos).catch((e) => setError(String(e)));
  }, []);

  return (
    <div>
      <h2 style={{ marginBottom: 4 }}>Dashboard</h2>
      <p style={{ color: "var(--muted)", marginBottom: 24 }}>
        Repositories, snapshots, and recent activity.
      </p>

      <div className="grid">
        <div className="card stat">
          <div className="value">{repos ? repos.length : "—"}</div>
          <div className="label">Repositories</div>
        </div>
        <div className="card stat">
          <div className="value">
            <Link to="/repositories/new">+ Ingest</Link>
          </div>
          <div className="label">Add a repository</div>
        </div>
        <div className="card stat">
          <div className="value">
            <Link to="/evals">View</Link>
          </div>
          <div className="label">Evaluation dashboard</div>
        </div>
      </div>

      <div className="card">
        <h2>Repositories</h2>
        {error && <p className="error-state">Could not load repositories: {error}</p>}
        {!error && repos === null && <p className="empty-state">Loading…</p>}
        {!error && repos !== null && repos.length === 0 && (
          <p className="empty-state">
            No repositories ingested yet. <Link to="/repositories/new">Ingest one</Link> to get started.
          </p>
        )}
        {repos && repos.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Source</th>
                <th>Created</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {repos.map((r) => (
                <tr key={r.id}>
                  <td>{r.display_name}</td>
                  <td>
                    <Badge status={r.source_type} /> {r.source_uri}
                  </td>
                  <td>{new Date(r.created_at).toLocaleString()}</td>
                  <td>
                    <Link to={`/repositories/${r.id}`}>Explore →</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

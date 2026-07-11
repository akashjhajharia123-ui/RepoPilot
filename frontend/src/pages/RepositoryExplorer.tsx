import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { Badge } from "../components/Badge";
import type { Snapshot } from "../types/api";

export function RepositoryExplorer() {
  const { repositoryId } = useParams<{ repositoryId: string }>();
  const [snapshots, setSnapshots] = useState<Snapshot[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [indexing, setIndexing] = useState(false);

  function refresh() {
    if (!repositoryId) return;
    api.listSnapshots(repositoryId).then(setSnapshots).catch((e) => setError(String(e)));
  }

  useEffect(refresh, [repositoryId]);

  async function reindex(snapshotId: string) {
    setIndexing(true);
    try {
      await api.indexSnapshot(snapshotId);
      refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setIndexing(false);
    }
  }

  return (
    <div>
      <h2>Repository explorer</h2>
      {error && <p className="error-state">{error}</p>}
      {!error && snapshots === null && <p className="empty-state">Loading…</p>}
      {snapshots?.map((snap) => (
        <div className="card" key={snap.id}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <h2 style={{ margin: 0 }}>Snapshot {snap.id.slice(0, 8)}</h2>
            <Badge status={snap.status} />
          </div>
          <p style={{ color: "var(--muted)", fontSize: 13 }}>
            Commit: {snap.commit_sha ?? "unknown"} &middot; {snap.file_count} files indexed
          </p>
          <table>
            <thead>
              <tr>
                <th>Language</th>
                <th>File count</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(snap.language_summary).map(([lang, count]) => (
                <tr key={lang}>
                  <td>{lang}</td>
                  <td>{count}</td>
                </tr>
              ))}
              {Object.keys(snap.language_summary).length === 0 && (
                <tr>
                  <td colSpan={2} className="empty-state">
                    Not indexed yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
            <button onClick={() => reindex(snap.id)} disabled={indexing}>
              {indexing ? "Indexing…" : "(Re)Index this snapshot"}
            </button>
            <Link to={`/issues/new?snapshot=${snap.id}`}>
              <button type="button">Submit an issue against this snapshot</button>
            </Link>
          </div>
        </div>
      ))}
    </div>
  );
}

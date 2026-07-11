import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";

export function RepositoryIngest() {
  const [mode, setMode] = useState<"local" | "url">("local");
  const [path, setPath] = useState("");
  const [url, setUrl] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const repo =
        mode === "local"
          ? await api.createRepositoryLocal(path, displayName || undefined)
          : await api.createRepositoryFromUrl(url, displayName || undefined);
      navigate(`/repositories/${repo.id}`);
    } catch (err) {
      setError(String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>Ingest a repository</h2>
      <p style={{ color: "var(--muted)" }}>
        RepoPilot copies a local path or shallow-clones a public Git URL into an
        immutable snapshot. Your original repository is never modified.
      </p>

      <div className="card" style={{ maxWidth: 480 }}>
        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          <button
            onClick={() => setMode("local")}
            style={{ background: mode === "local" ? "var(--accent)" : "var(--surface-alt)" }}
          >
            Local path
          </button>
          <button
            onClick={() => setMode("url")}
            style={{ background: mode === "url" ? "var(--accent)" : "var(--surface-alt)" }}
          >
            Public Git URL
          </button>
        </div>

        <form onSubmit={submit}>
          {mode === "local" ? (
            <>
              <label>Local repository path</label>
              <input
                value={path}
                onChange={(e) => setPath(e.target.value)}
                placeholder="/path/to/repository"
                required
              />
            </>
          ) : (
            <>
              <label>Public Git URL</label>
              <input
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://github.com/owner/repo.git"
                required
              />
            </>
          )}
          <label>Display name (optional)</label>
          <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />

          {error && <p className="error-state">{error}</p>}
          <button type="submit" disabled={busy}>
            {busy ? "Ingesting…" : "Ingest repository"}
          </button>
        </form>
      </div>
    </div>
  );
}

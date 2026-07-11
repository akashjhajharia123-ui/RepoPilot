import type {
  EvidenceEntry,
  Issue,
  Repository,
  Run,
  RunEvent,
  Snapshot,
} from "../types/api";

const BASE = "/api/v1";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listRepositories: () => request<Repository[]>("/repositories"),
  createRepositoryLocal: (path: string, display_name?: string) =>
    request<Repository>("/repositories", {
      method: "POST",
      body: JSON.stringify({ path, display_name }),
    }),
  createRepositoryFromUrl: (url: string, display_name?: string, branch?: string) =>
    request<Repository>("/repositories/from-url", {
      method: "POST",
      body: JSON.stringify({ url, display_name, branch }),
    }),
  listSnapshots: (repositoryId: string) =>
    request<Snapshot[]>(`/repositories/${repositoryId}/snapshots`),
  getSnapshot: (snapshotId: string) => request<Snapshot>(`/snapshots/${snapshotId}`),
  indexSnapshot: (snapshotId: string) =>
    request<Snapshot>(`/snapshots/${snapshotId}/index`, { method: "POST" }),
  createIssue: (snapshot_id: string, title: string, description: string) =>
    request<Issue>("/issues", {
      method: "POST",
      body: JSON.stringify({ snapshot_id, title, description }),
    }),
  getIssue: (issueId: string) => request<Issue>(`/issues/${issueId}`),
  createRun: (issueId: string) =>
    request<Run>(`/issues/${issueId}/runs`, { method: "POST" }),
  getRun: (runId: string) => request<Run>(`/runs/${runId}`),
  getRunEvents: (runId: string) => request<RunEvent[]>(`/runs/${runId}/events`),
  getRunEvidence: (runId: string) => request<EvidenceEntry[]>(`/runs/${runId}/evidence`),
};

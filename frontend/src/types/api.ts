export interface Repository {
  id: string;
  source_type: string;
  source_uri: string;
  display_name: string;
  default_branch: string | null;
  created_at: string;
}

export interface Snapshot {
  id: string;
  repository_id: string;
  commit_sha: string | null;
  status: string;
  file_count: number;
  language_summary: Record<string, number>;
  indexed_at: string | null;
  created_at: string;
}

export interface Issue {
  id: string;
  snapshot_id: string;
  title: string;
  description: string;
  status: string;
  created_at: string;
}

export interface ConfidenceResult {
  label: "LOW" | "MEDIUM" | "HIGH";
  score: number;
  contributing_factors: string[];
}

export interface FinalRunResult {
  status: "SUCCEEDED" | "FAILED" | "NEEDS_REVIEW";
  summary: string;
  diff: string | null;
  evidence: EvidenceEntry[];
  confidence: ConfidenceResult;
  unresolved_risks: string[];
  limitations: string[];
}

export interface EvidenceEntry {
  path: string;
  start_line: number;
  end_line: number;
  score: number;
  reason: string;
}

export interface Run {
  id: string;
  issue_id: string;
  status: string;
  current_state: string;
  provider: string;
  model_name: string;
  iteration_count: number;
  started_at: string;
  finished_at: string | null;
  result_json: FinalRunResult | null;
}

export interface RunEvent {
  sequence_number: number;
  event_type: string;
  state: string;
  payload: Record<string, unknown>;
  created_at: string;
}

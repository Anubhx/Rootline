export type Severity = "SEV1" | "SEV2" | "SEV3";
export type Confidence = "low" | "medium" | "high";
export type ReportStatus = "conclusive" | "inconclusive";

export interface IndexEntry {
  slug: string;
  number: number;
  title: string;
  service: string;
  severity: Severity;
  summary: string;
  started_at: string;
  result: { status: ReportStatus; category: string; confidence: Confidence };
}

export interface ServiceInfo {
  name: string;
  owner: string;
  dependencies: string[];
}

export interface Change {
  id: string;
  service: string;
  ts: string;
  version: string;
  kind: "code" | "config";
  commit: { sha: string; author: string; message: string; files: string[] } | null;
}

export interface Series {
  service: string;
  metric: string;
  unit: string;
  points: [string, number][];
}

export interface Claim {
  text: string;
  evidence_ids: string[];
}
export interface InterpClaim extends Claim {
  confidence: Confidence;
  confidence_reason: string;
}
export interface ReportAction {
  title: string;
  kind: "read" | "write";
  risk: string;
  rollback_path: string;
  evidence_ids: string[];
  requires_approval: boolean;
}
export interface Report {
  headline: string;
  status: ReportStatus;
  category: string;
  facts: Claim[];
  interpretation: InterpClaim[];
  actions: ReportAction[];
  unknowns: string[];
  rejections: { section: string; text: string; reason: string }[];
  demoted: boolean;
}

export interface Decision {
  status: ReportStatus;
  category: string;
  culprit: string | null;
  confidence: Confidence;
  confidence_reason: string;
  source: "rules" | "model";
  disagreement: string | null;
}

export interface Hypothesis {
  claim: string;
  category: string;
  prediction: string;
  status: "supported" | "refuted" | "unsupported" | "inconclusive";
  supporting_ids: string[];
  contradicting_ids: string[];
  dropped_ids: string[];
}

export interface RuledOut {
  candidate: string;
  reason: string;
  evidence_ids: string[];
}

export interface TimelineEvent {
  ts: string;
  kind: "deploy" | "metric_onset" | "first_error" | "restart" | "telemetry_gap" | "alert";
  service: string;
  title: string;
  evidence_ids: string[];
}

export interface Passage {
  id: string;
  document_id: string;
  title: string;
  kind: string;
  heading: string;
  text: string;
  score: number;
  stale: boolean;
  superseded_by: string | null;
}

export interface RunEvent {
  seq: number;
  type: string;
  node: string;
  tool?: string;
  status?: string;
  n_records?: number;
  count?: number;
}

export interface ToolCall {
  seq: number;
  tool: string;
  status: "ok" | "empty" | "no_coverage" | "failed";
  error: string | null;
  n_records: number;
}

export interface Fixture {
  slug: string;
  number: number;
  title: string;
  incident: {
    id: string;
    service: string;
    severity: Severity;
    started_at: string;
    summary: string;
    alert: { id: string; metric: string; threshold: number };
  };
  window: { start: string; end: string };
  services: ServiceInfo[];
  changes: Change[];
  series: Series[];
  investigation: {
    mode: string;
    status: string;
    blind: boolean;
    finding: { category: string; summary: string };
    decision: Decision;
    ruled_out: RuledOut[];
    timeline: TimelineEvent[];
    hypotheses: Hypothesis[];
    report: Report;
    passages: Passage[];
    events: RunEvent[];
    llm: { calls_used: number; degraded_stages: string[] };
    tool_audit: ToolCall[];
    tool_calls_used: number;
  };
  evidence: Record<string, Record<string, unknown>>;
}

export interface EvalRow {
  slug: string;
  number: number;
  truth: { category: string; culprit: string | null; inconclusive: boolean };
  answer: { status: ReportStatus; category: string; culprit: string | null; confidence: Confidence };
  category_correct: boolean;
  culprit_correct: boolean;
  key_record_recall: number | null;
  key_series_recall: number | null;
  decoy_blamed: boolean;
  wrong_and_conclusive: boolean;
  runbook_first: boolean | null;
  tool_calls: number;
  model_calls: number;
}
export interface EvalRate {
  correct: number;
  of: number;
}
export interface EvalGroup {
  summary: {
    scenarios: number;
    category: EvalRate;
    culprit: EvalRate;
    runbook_first: EvalRate;
    inconclusive_handled: EvalRate;
    mean_key_record_recall: number | null;
    mean_key_series_recall: number | null;
    decoys_blamed: number;
    wrong_and_conclusive: number;
    all_within_budget: boolean;
    model_calls: number;
  };
  scenarios: EvalRow[];
}
export interface EvalReport {
  mode: string;
  development: EvalGroup;
  held_out: EvalGroup;
}

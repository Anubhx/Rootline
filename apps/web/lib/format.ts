import type { Confidence, Severity } from "@/lib/types";

const pad = (n: number) => String(n).padStart(2, "0");

/** HH:MM:SS in UTC. Incident times are always UTC so the demo reads the same everywhere. */
export function clock(iso: string, seconds = true): string {
  const d = new Date(iso);
  const base = `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`;
  return seconds ? `${base}:${pad(d.getUTCSeconds())}` : base;
}

export function dateTime(iso: string): string {
  const d = new Date(iso);
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${clock(iso, false)} UTC`;
}

export function minutesBetween(a: string, b: string): number {
  return Math.round((new Date(b).getTime() - new Date(a).getTime()) / 60000);
}

export function metricLabel(metric: string): string {
  return (
    {
      error_rate: "Error rate",
      latency_p95_ms: "p95 latency",
      memory_mb: "Memory",
      db_pool_in_use: "DB connections in use",
      queue_depth: "Queue depth",
      enqueued_per_min: "Enqueued per minute",
      processed_per_min: "Processed per minute",
    }[metric] ?? metric
  );
}

export function metricValue(metric: string, v: number): string {
  if (metric === "error_rate") return `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`;
  if (metric === "latency_p95_ms") return v >= 1000 ? `${(v / 1000).toFixed(1)} s` : `${Math.round(v)} ms`;
  if (metric === "memory_mb") return `${Math.round(v)} MB`;
  return Math.round(v).toLocaleString("en-US");
}

export const CATEGORY_LABEL: Record<string, string> = {
  bad_deploy: "Bad deploy",
  db_pool_exhaustion: "Database pool exhaustion",
  dependency_503: "Dependency failure",
  memory_leak: "Memory leak",
  queue_backlog: "Queue backlog",
  bad_timeout_config: "Timeout misconfiguration",
  insufficient_evidence: "Inconclusive",
};

export const NODE_LABEL: Record<string, string> = {
  intake: "Intake",
  baseline: "Baseline",
  plan: "Plan",
  gather: "Gather",
  retrieve: "Retrieve runbooks",
  hypothesise: "Hypothesise",
  test: "Test",
  gate: "Gate",
  report: "Report",
  verify: "Verify",
  approve: "Approval",
};

export const NODE_HINT: Record<string, string> = {
  intake: "Normalise the alert and time window",
  baseline: "Code compares onsets, deploys and dependencies",
  plan: "Choose extra queries, if any",
  gather: "Run those queries",
  retrieve: "Find runbooks and past postmortems",
  hypothesise: "List competing causes",
  test: "Check every cited ID against the records",
  gate: "Conclude, look again, or stay inconclusive",
  report: "Write facts, interpretation and actions",
  verify: "Delete any claim whose evidence ID does not exist",
  approve: "Pause until a human decides",
};

export const SEVERITY_ORDER: Severity[] = ["SEV1", "SEV2", "SEV3"];
export const CONFIDENCE_LEVEL: Record<Confidence, number> = { low: 1, medium: 2, high: 3 };

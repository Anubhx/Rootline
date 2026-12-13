/**
 * Maps the API readiness payload to what the UI shows.
 *
 * Rule from CLAUDE.md: a failed or unanswered check is never "no issue found".
 * Anything we cannot read, or cannot trust, becomes `error`, `partial` or
 * `inconclusive`. Only an affirmative answer from every check is `ok`.
 */

export type CheckState = "ok" | "failing" | "unknown";

export type Check = { state: CheckState; detail: string };
export type Checks = Record<string, Check>;

export type HealthView =
  | { kind: "ok"; checks: Checks }
  | { kind: "failing"; checks: Checks }
  | { kind: "partial"; checks: Checks }
  | { kind: "inconclusive"; checks: Checks }
  | { kind: "empty" }
  | { kind: "error"; reason: string };

const STATES: readonly string[] = ["ok", "failing", "unknown"];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseChecks(value: unknown): Checks | null {
  if (!isRecord(value)) return null;
  const out: Checks = {};
  for (const [name, raw] of Object.entries(value)) {
    if (!isRecord(raw)) return null;
    const { state, detail } = raw;
    if (typeof state !== "string" || !STATES.includes(state)) return null;
    if (typeof detail !== "string") return null;
    out[name] = { state: state as CheckState, detail };
  }
  return out;
}

export function toHealthView(payload: unknown): HealthView {
  if (!isRecord(payload)) return { kind: "error", reason: "Unexpected response from the API" };
  const checks = parseChecks(payload.checks);
  if (checks === null) return { kind: "error", reason: "Unexpected response from the API" };

  const states = Object.values(checks).map((c) => c.state);
  if (states.length === 0) return { kind: "empty" };
  // Judge by the individual checks, not the API's own top-level status.
  if (states.includes("failing")) return { kind: "failing", checks };
  if (states.every((s) => s === "ok")) return { kind: "ok", checks };
  if (states.includes("ok")) return { kind: "partial", checks };
  return { kind: "inconclusive", checks };
}

export type Fetcher = (input: string, init?: RequestInit) => Promise<Response>;

export async function fetchHealth(
  baseUrl: string,
  fetcher: Fetcher = fetch,
  timeoutMs = 3000,
): Promise<HealthView> {
  try {
    // 503 carries a valid body that says which check failed, so status is not inspected.
    const base = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
    const res = await fetcher(new URL("health/ready", base).toString(), {
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    });
    return toHealthView(await res.json());
  } catch {
    return { kind: "error", reason: "API unreachable" };
  }
}

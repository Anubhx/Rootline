import type { Decision as Approval } from "@/components/investigation/approval";
import { changeLabel } from "@/lib/derive";
import { CATEGORY_LABEL, clock, dateTime, metricLabel, minutesBetween } from "@/lib/format";
import type { Change, Fixture } from "@/lib/types";

/** What a responder needs first. All of it is computed here from records, never by a model. */

export function offsetLabel(alertTs: string, ts: string): string {
  const m = minutesBetween(alertTs, ts);
  if (m === 0) return "at alert";
  return `${Math.abs(m)} min ${m < 0 ? "before" : "after"}`;
}

export function lastChangeBefore(changes: Change[], alertTs: string): Change | null {
  const limit = Date.parse(alertTs);
  const earlier = changes.filter((c) => Date.parse(c.ts) <= limit);
  return earlier.sort((a, b) => Date.parse(b.ts) - Date.parse(a.ts))[0] ?? null;
}

export function peakOfAlertMetric(f: Fixture): number | null {
  const { service, alert } = f.incident;
  const points = f.series.find((s) => s.service === service && s.metric === alert.metric)?.points ?? [];
  return points.length ? Math.max(...points.map(([, v]) => v)) : null;
}

export function plainTitle(title: string): string {
  return title.replace(/\b[a-z]+(_[a-z0-9]+)+\b/g, (code) => {
    const label = metricLabel(code);
    if (label === code) return code;
    return /^p\d/.test(label) ? label : label.charAt(0).toLowerCase() + label.slice(1);
  });
}

/** Plain text for a chat channel or ticket. */
export function handover(f: Fixture, decisions: Record<number, Approval>): string {
  const { decision, report, timeline } = f.investigation;
  const at = f.incident.started_at;
  const ok = decision.status === "conclusive";
  const lines = [
    `${f.incident.severity} ${f.incident.service}: ${f.title}`,
    `Alert: ${f.incident.summary} (${dateTime(at)})`,
    ok
      ? `Result: ${CATEGORY_LABEL[decision.category] ?? decision.category} (${decision.confidence} confidence)`
      : `Result: Inconclusive (${decision.confidence} confidence)`,
    report.headline,
    `Why: ${decision.confidence_reason}`,
  ];
  if (ok && decision.culprit) lines.push(`Pointing at: ${changeLabel(f, decision.culprit)}`);

  lines.push("", "Timeline (UTC)");
  for (const e of timeline) {
    lines.push(`- ${clock(e.ts, false)}, ${offsetLabel(at, e.ts)}: ${plainTitle(e.title)} [${e.evidence_ids.join(", ")}]`);
  }

  if (report.actions.length) lines.push("", "Next steps");
  report.actions.forEach((a, i) => {
    const d = decisions[i];
    const state = !a.requires_approval ? "read only" : d ? `${d.status} by ${d.by}` : "waiting for approval";
    lines.push(`- ${a.title} (${state})`);
  });

  if (report.unknowns.length) lines.push("", "Not known", ...report.unknowns.map((u) => `- ${u}`));
  lines.push("", "Synthetic data, recorded run.");
  return lines.join("\n");
}

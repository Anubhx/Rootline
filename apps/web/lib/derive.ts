import type { Fixture, Series } from "@/lib/types";

export interface Onset {
  service: string;
  metric: string;
  ts: string;
}

/** The alerting metric goes first so it gets the tall row in the chart. */
export function orderedSeries(f: Fixture): Series[] {
  const { service } = f.incident;
  const metric = f.incident.alert.metric;
  const rank = (s: Series) => (s.service === service && s.metric === metric ? 0 : s.service === service ? 1 : 2);
  return [...f.series].sort((a, b) => rank(a) - rank(b));
}

/** Metric IDs look like met:<service>:<metric>:<minute>, so the onset's series can be read from them. */
export function onsetsOf(f: Fixture): Onset[] {
  const out: Onset[] = [];
  for (const e of f.investigation.timeline) {
    if (e.kind !== "metric_onset") continue;
    const id = e.evidence_ids.find((i) => i.startsWith("met:"));
    if (!id) continue;
    const [, service, metric] = id.split(":");
    out.push({ service, metric, ts: e.ts });
  }
  return out;
}

export function citationOrderOf(f: Fixture): string[] {
  const inv = f.investigation;
  const lists: string[][] = [
    ...inv.report.facts.map((c) => c.evidence_ids),
    ...inv.report.interpretation.map((c) => c.evidence_ids),
    ...inv.hypotheses.flatMap((h) => [h.supporting_ids, h.contradicting_ids]),
    ...inv.ruled_out.map((r) => r.evidence_ids),
    ...inv.report.actions.map((a) => a.evidence_ids),
    ...inv.timeline.map((e) => e.evidence_ids),
    [...inv.passages.map((p) => p.id)],
  ];
  const seen = new Set<string>();
  for (const ids of lists) for (const id of ids) seen.add(id);
  return [...seen];
}

export function changeLabel(f: Fixture, id: string): string {
  const c = f.changes.find((x) => x.id === id);
  return c ? `${c.service} ${c.version}` : id;
}

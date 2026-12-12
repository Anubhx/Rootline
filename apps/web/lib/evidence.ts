export type EvidenceKind = "Deploy" | "Metric" | "Log" | "Trace" | "Runbook" | "Alert" | "Commit";

export function evidenceKind(id: string): EvidenceKind {
  if (id.startsWith("dep:")) return "Deploy";
  if (id.startsWith("met:")) return "Metric";
  if (id.startsWith("log:")) return "Log";
  if (id.startsWith("span:")) return "Trace";
  if (id.startsWith("chunk:")) return "Runbook";
  if (id.startsWith("alert:")) return "Alert";
  return "Commit";
}

export function evidenceTime(rec: Record<string, unknown> | undefined): string | null {
  if (!rec) return null;
  const t = (rec.ts ?? rec.fired_at) as string | undefined;
  return t ?? null;
}

/** IDs in the order a reader meets them, so [1] is the first thing cited and numbering is stable. */
export function citationOrder(sections: string[][]): string[] {
  const seen = new Set<string>();
  for (const ids of sections) for (const id of ids) seen.add(id);
  return [...seen];
}

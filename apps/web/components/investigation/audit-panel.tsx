import { ScrollText } from "lucide-react";
import type { Decision } from "@/components/investigation/approval";
import { SectionLabel } from "@/components/page";
import { clock } from "@/lib/format";
import type { Fixture } from "@/lib/types";

/** What a reviewer would read afterwards. Decisions you make in the demo appear here immediately. */
export function AuditPanel({ f, decisions, started }: { f: Fixture; decisions: Record<number, Decision>; started: boolean }) {
  const writes = f.investigation.report.actions.map((a, i) => ({ a, i })).filter(({ a }) => a.requires_approval);
  const rows: { key: string; at?: string; text: string }[] = [];
  if (started) {
    rows.push({ key: "start", text: `Investigation ran in ${f.investigation.mode} mode` });
    rows.push({ key: "reads", text: `${f.investigation.tool_audit.length} read-only tool calls logged` });
    for (const { a, i } of writes) {
      rows.push({ key: `req${i}`, text: `Approval requested: ${a.title}` });
      const d = decisions[i];
      if (d) rows.push({ key: `dec${i}`, at: d.at, text: `${d.status === "approved" ? "Approved" : "Rejected"} by ${d.by}: “${d.reason}”` });
      if (d?.status === "approved") rows.push({ key: `run${i}`, at: d.at, text: "Executed in the simulator" });
    }
  }
  return (
    <section aria-label="Audit trail">
      <SectionLabel>Audit trail</SectionLabel>
      {rows.length === 0 ? (
        <p className="mt-2 text-xs text-muted-foreground">Nothing yet.</p>
      ) : (
        <ol className="mt-2.5 space-y-2">
          {rows.map((r) => (
            <li key={r.key} className="flex gap-2 text-xs text-foreground">
              <ScrollText className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
              <span className="min-w-0">
                {r.at && <span className="mr-1.5 font-mono tabular-nums text-muted-foreground">{clock(r.at)}</span>}
                {r.text}
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

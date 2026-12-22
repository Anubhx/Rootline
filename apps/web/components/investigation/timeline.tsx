import { Citations } from "@/components/evidence/chip";
import { SectionLabel } from "@/components/page";
import { clock } from "@/lib/format";
import { offsetLabel, plainTitle } from "@/lib/triage";
import type { Fixture } from "@/lib/types";

export function Timeline({ f }: { f: Fixture }) {
  const { timeline } = f.investigation;
  return (
    <section aria-labelledby="timeline-heading">
      <SectionLabel>
        <span id="timeline-heading">What happened, in order</span>
      </SectionLabel>
      {timeline.length === 0 ? (
        <p className="mt-2 text-[13px] text-muted-foreground">No events could be placed in time.</p>
      ) : (
        <ol aria-labelledby="timeline-heading" className="mt-3">
          {timeline.map((e, k) => (
            <li key={k} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-3">
              <span className="pb-3 text-right">
                <span className="block font-mono text-xs tabular-nums text-foreground-strong">{clock(e.ts, false)}</span>
                <span className="block text-xs text-muted-foreground">{offsetLabel(f.incident.started_at, e.ts)}</span>
              </span>
              <span className="relative border-l pb-3 pl-4 text-sm text-foreground [overflow-wrap:anywhere]">
                <span aria-hidden="true" className="absolute -left-[3.5px] top-1.5 size-1.5 rounded-full bg-muted-foreground" />
                {plainTitle(e.title)} <Citations ids={e.evidence_ids} />
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

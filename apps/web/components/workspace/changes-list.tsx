import { CircleSlash, FileCode2, Settings2 } from "lucide-react";
import { clock, minutesBetween } from "@/lib/format";
import type { Fixture } from "@/lib/types";

export function ChangesList({ f }: { f: Fixture }) {
  const setAside = new Map(f.investigation.ruled_out.map((r) => [r.candidate, r.reason]));
  const changes = [...f.changes].sort((a, b) => b.ts.localeCompare(a.ts));
  if (changes.length === 0) {
    return <p className="p-4 text-sm text-muted-foreground">No deploys or config changes in the hour before the alert.</p>;
  }
  return (
    <ol className="divide-y">
      {changes.map((c) => {
        const before = minutesBetween(c.ts, f.incident.started_at);
        return (
          <li key={c.id} className="p-3.5">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              {c.kind === "config" ? <Settings2 className="size-4 text-muted-foreground" aria-hidden="true" /> : <FileCode2 className="size-4 text-muted-foreground" aria-hidden="true" />}
              <span className="font-mono text-[13px] font-medium text-foreground-strong">
                {c.service} {c.version}
              </span>
              <span className="rounded-sm bg-muted px-1.5 font-mono text-[11px] text-foreground">{c.kind}</span>
              <span className="ml-auto font-mono text-xs tabular-nums text-muted-foreground">
                {clock(c.ts, false)} · {before} min before alert
              </span>
            </div>
            {c.commit && (
              <p className="mt-1.5 text-[13px] text-foreground">
                {c.commit.message}
                <span className="text-muted-foreground"> · {c.commit.author}</span>
              </p>
            )}
            {c.commit && <p className="mt-0.5 break-words font-mono text-[11px] text-muted-foreground">{c.commit.files.join("  ")}</p>}
            {setAside.has(c.id) && (
              <p className="mt-2 flex items-start gap-1.5 rounded-md bg-muted p-2 text-xs text-foreground">
                <CircleSlash className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
                <span>
                  <strong className="font-medium">Set aside by the investigation.</strong> {setAside.get(c.id)}
                </span>
              </p>
            )}
          </li>
        );
      })}
    </ol>
  );
}

"use client";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { evidenceKind, evidenceTime } from "@/lib/evidence";
import { clock } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useEvidence } from "@/components/evidence/provider";

/** A numbered citation, like a footnote. One click opens the raw record. */
export function EvidenceChip({ id, className }: { id: string; className?: string }) {
  const { ordinal, evidence, open } = useEvidence();
  const n = ordinal(id);
  const kind = evidenceKind(id);
  const t = evidenceTime(evidence[id]);
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <button
            type="button"
            onClick={() => open(id)}
            aria-label={`Open evidence ${n ?? ""} ${kind}, ${id}`.replace("  ", " ")}
            className={cn(
              "mx-px inline-flex h-5 min-w-5 cursor-pointer items-center justify-center rounded-sm border bg-card px-1 align-baseline font-mono text-[11px] font-medium leading-none text-accent-foreground transition-colors hover:border-primary hover:bg-accent",
              className,
            )}
          />
        }
      >
        {n ?? "?"}
      </TooltipTrigger>
      <TooltipContent className="font-mono text-xs">
        {kind}
        {t ? ` · ${clock(t)}` : ""}
        <span className="block text-[11px] opacity-70">{id}</span>
      </TooltipContent>
    </Tooltip>
  );
}

export function Citations({ ids, className }: { ids: string[]; className?: string }) {
  return (
    <span className={cn("inline-flex flex-wrap items-center gap-0.5", className)}>
      {ids.map((id) => (
        <EvidenceChip key={id} id={id} />
      ))}
    </span>
  );
}

"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

export interface InspectorClaim {
  text: string;
  id: string;
  record: string;
}

/** The product's one idea, to try: pick a claim, read the record it came from. */
export function ClaimInspector({ claims }: { claims: InspectorClaim[] }) {
  const [picked, setPicked] = useState(0);
  const claim = claims[picked];

  return (
    <div className="grid overflow-hidden rounded-lg border bg-card lg:grid-cols-[1.1fr_1fr]">
      <div role="group" aria-label="Claims from the recorded run" className="divide-y">
        {claims.map((c, i) => (
          <button
            key={c.id}
            type="button"
            aria-pressed={i === picked}
            onClick={() => setPicked(i)}
            className={cn(
              "flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-muted",
              i === picked && "bg-accent hover:bg-accent",
            )}
          >
            <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-sm border bg-card font-mono text-xs text-foreground-strong">
              {i + 1}
            </span>
            <span className="min-w-0 break-words text-[15px] leading-snug text-foreground-strong">{c.text}</span>
          </button>
        ))}
      </div>
      <section aria-label="Raw record" className="min-w-0 border-t bg-muted p-4 lg:border-l lg:border-t-0">
        <p className="break-all font-mono text-xs text-foreground">{claim.id}</p>
        <pre tabIndex={0} className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap break-words font-mono text-xs leading-relaxed text-foreground-strong">
          {claim.record}
        </pre>
      </section>
    </div>
  );
}

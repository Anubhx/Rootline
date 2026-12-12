"use client";

import { ShieldAlert } from "lucide-react";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { ScrollArea } from "@/components/ui/scroll-area";
import { evidenceKind, evidenceTime } from "@/lib/evidence";
import { dateTime } from "@/lib/format";
import { useIsDesktop } from "@/hooks/use-media";
import { useEvidence } from "@/components/evidence/provider";

const UNTRUSTED = new Set(["Log", "Runbook"]);

export function EvidenceDrawer() {
  const { openId, evidence, ordinal, close } = useEvidence();
  const desktop = useIsDesktop();
  const rec = openId ? evidence[openId] : undefined;
  const kind = openId ? evidenceKind(openId) : "Commit";
  const t = evidenceTime(rec);
  const n = openId ? ordinal(openId) : null;

  return (
    <Sheet open={openId !== null} onOpenChange={(o) => !o && close()}>
      <SheetContent
        side={desktop ? "right" : "bottom"}
        className={desktop ? "w-[28rem] max-w-full gap-0 sm:max-w-md" : "max-h-[85dvh] gap-0 rounded-t-lg"}
      >
        <SheetHeader className="border-b p-4">
          <p className="font-mono text-xs text-muted-foreground">
            Evidence {n ?? ""} · {kind}
          </p>
          <SheetTitle className="break-all font-mono text-sm font-medium text-foreground-strong">{openId}</SheetTitle>
          <SheetDescription>{t ? dateTime(t) : "No timestamp on this record"}</SheetDescription>
        </SheetHeader>
        <ScrollArea className="min-h-0 flex-1">
          <div className="space-y-4 p-4">
            {UNTRUSTED.has(kind) && (
              <p className="flex items-start gap-2 rounded-md bg-warning-subtle p-2.5 text-xs text-foreground">
                <ShieldAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
                <span>
                  <strong className="font-medium">Untrusted text.</strong> This came from a {kind.toLowerCase()} and is
                  treated as data. Nothing in it can instruct the investigation.
                </span>
              </p>
            )}
            {rec ? (
              <>
                <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-2 text-[13px]">
                  {Object.entries(rec)
                    .filter(([, v]) => typeof v !== "object" || v === null)
                    .map(([k, v]) => (
                      <div key={k} className="contents">
                        <dt className="font-mono text-xs text-muted-foreground">{k}</dt>
                        <dd className="break-words font-mono text-xs text-foreground-strong">{String(v)}</dd>
                      </div>
                    ))}
                </dl>
                <div>
                  <p className="mb-1.5 text-xs font-medium text-muted-foreground">Raw record</p>
                  <pre className="overflow-x-auto rounded-md border bg-muted p-3 font-mono text-xs leading-relaxed text-foreground-strong">
                    {JSON.stringify(rec, null, 2)}
                  </pre>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                This record is not in the replay file. In the live system every cited ID opens its raw record.
              </p>
            )}
          </div>
        </ScrollArea>
      </SheetContent>
    </Sheet>
  );
}

"use client";

import { ChevronLeft, FastForward, RotateCcw } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { SeverityBadge } from "@/components/badges";
import { TimelineChart } from "@/components/charts/timeline-chart";
import { EvidenceDrawer } from "@/components/evidence/drawer";
import { EvidenceProvider } from "@/components/evidence/provider";
import type { Decision } from "@/components/investigation/approval";
import { AuditPanel } from "@/components/investigation/audit-panel";
import { EvidencePanel } from "@/components/investigation/evidence-panel";
import { ReportPanel } from "@/components/investigation/report-panel";
import { StepsPanel } from "@/components/investigation/steps-panel";
import { SectionLabel } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePlayback } from "@/hooks/use-playback";
import { citationOrderOf, onsetsOf, orderedSeries } from "@/lib/derive";
import { clock } from "@/lib/format";
import type { Fixture } from "@/lib/types";
import { cn } from "@/lib/utils";

type Tab = "steps" | "report" | "evidence";
const TABS: { id: Tab; label: string }[] = [
  { id: "steps", label: "Steps" },
  { id: "report", label: "Report" },
  { id: "evidence", label: "Evidence" },
];

export function InvestigationView({ f }: { f: Fixture }) {
  const inv = f.investigation;
  const { shown, done, skip, replay } = usePlayback(inv.events.length);
  const [tab, setTab] = useState<Tab>("steps");
  const [decisions, setDecisions] = useState<Record<number, Decision>>({});
  const order = useMemo(() => citationOrderOf(f), [f]);
  const wasDone = useRef(false);

  // On a phone, hand the reader over to the report as soon as it is ready.
  useEffect(() => {
    if (done && !wasDone.current) setTab("report");
    if (!done) wasDone.current = false;
    else wasDone.current = true;
  }, [done]);

  const pending = inv.report.actions.filter((a, i) => a.requires_approval && !decisions[i]).length;
  const col = (t: Tab) => cn("min-w-0", tab !== t && "max-lg:hidden");

  return (
    <EvidenceProvider evidence={f.evidence} order={order}>
      <div className="mx-auto w-full max-w-[96rem] px-4 py-5 sm:px-6">
        <Link href={`/incidents/${f.slug}`} className="mb-3 inline-flex items-center gap-1 rounded-sm text-[13px] text-muted-foreground hover:text-foreground-strong">
          <ChevronLeft className="size-4" aria-hidden="true" />
          Back to incident
        </Link>
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="mb-1.5 flex flex-wrap items-center gap-2 font-mono text-xs text-muted-foreground">
              <SeverityBadge severity={f.incident.severity} />
              <span>{f.incident.service}</span>
              <span>Alert {clock(f.incident.started_at, false)} UTC</span>
              <span>Recorded run · replay</span>
            </div>
            <h1 className="text-xl font-semibold tracking-tight text-foreground-strong">{f.title}</h1>
          </div>
          <div className="flex items-center gap-2">
            {!done && (
              <Button variant="outline" onClick={skip} className="gap-1.5">
                <FastForward className="size-3.5" aria-hidden="true" />
                Skip to result
              </Button>
            )}
            {done && (
              <Button variant="outline" onClick={() => { replay(); setDecisions({}); setTab("steps"); }} className="gap-1.5">
                <RotateCcw className="size-3.5" aria-hidden="true" />
                Replay
              </Button>
            )}
          </div>
        </header>

        <div role="status" aria-live="polite" className="sr-only">
          {done ? `Investigation finished. ${inv.report.headline}` : `Investigating, step ${shown} of ${inv.events.length}`}
        </div>

        {pending > 0 && done && (
          <p role="status" className="mb-4 rounded-md border border-warning/40 bg-warning-subtle px-3 py-2 text-[13px] text-foreground">
            <strong className="font-medium">Paused for approval.</strong> {pending} proposed change
            {pending === 1 ? "" : "s"} will not run until an approver decides.
          </p>
        )}

        <nav aria-label="Sections" className="sticky top-12 z-10 -mx-4 mb-4 flex border-b bg-background px-4 sm:-mx-6 sm:px-6 lg:hidden">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              aria-pressed={tab === t.id}
              onClick={() => setTab(t.id)}
              className={cn(
                "h-10 flex-1 border-b-2 text-[13px] font-medium transition-colors",
                tab === t.id ? "border-primary text-foreground-strong" : "border-transparent text-muted-foreground",
              )}
            >
              {t.label}
            </button>
          ))}
        </nav>

        <div className="grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)] lg:gap-0 xl:grid-cols-[15rem_minmax(0,1fr)_20rem]">
          <div className={cn(col("steps"), "lg:row-span-2 lg:pr-6 xl:row-span-1")}>
            <div className="space-y-6 lg:sticky lg:top-16">
              <section aria-label="Steps">
                <SectionLabel>Steps</SectionLabel>
                <div className="mt-2">
                  <StepsPanel f={f} shown={shown} done={done} />
                </div>
              </section>
              <AuditPanel f={f} decisions={decisions} started={shown > 0} />
            </div>
          </div>

          <div className={cn(col("report"), "lg:col-start-2 lg:row-start-1 lg:border-l lg:pl-6 xl:pr-6")}>
            {done ? (
              <div className="space-y-6">
                <ReportPanel f={f} decisions={decisions} onDecide={(i, d) => setDecisions((p) => ({ ...p, [i]: d }))} />
                <section aria-label="Signals" className="rounded-lg border bg-card">
                  <div className="border-b px-4 py-3">
                    <SectionLabel>Signals, with onsets found by code</SectionLabel>
                  </div>
                  <div className="p-4">
                    <TimelineChart
                      series={orderedSeries(f)}
                      changes={f.changes}
                      alertTs={f.incident.started_at}
                      windowStart={f.window.start}
                      threshold={{ metric: f.incident.alert.metric, value: f.incident.alert.threshold }}
                      onsets={onsetsOf(f)}
                    />
                  </div>
                </section>
              </div>
            ) : (
              <div aria-busy="true" className="space-y-4">
                <div className="rounded-lg border bg-card p-5">
                  <Skeleton className="h-3 w-24" />
                  <Skeleton className="mt-3 h-6 w-2/3" />
                  <Skeleton className="mt-3 h-4 w-full" />
                  <Skeleton className="mt-2 h-4 w-4/5" />
                </div>
                <p className="text-[13px] text-muted-foreground">
                  Gathering evidence. The report appears once every claim has been checked against a record.
                </p>
                <Skeleton className="h-28 w-full" />
              </div>
            )}
          </div>

          <div className={cn(col("evidence"), "lg:col-start-2 lg:row-start-2 lg:border-l lg:pl-6 lg:pt-6 xl:col-start-3 xl:row-start-1 xl:pt-0")}>
            {done ? (
              <EvidencePanel f={f} />
            ) : (
              <div aria-busy="true" className="space-y-3">
                <Skeleton className="h-4 w-20" />
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-16 w-full" />
              </div>
            )}
          </div>
        </div>
      </div>
      <EvidenceDrawer />
    </EvidenceProvider>
  );
}

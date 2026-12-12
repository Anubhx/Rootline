import { Bell, Bug, CircleCheck, CircleSlash, CircleX, EyeOff, Rocket, RotateCcw, TrendingUp, Unplug, type LucideIcon } from "lucide-react";
import { Citations, EvidenceChip } from "@/components/evidence/chip";
import { SectionLabel } from "@/components/page";
import { clock } from "@/lib/format";
import type { Fixture, TimelineEvent, ToolCall } from "@/lib/types";
import { cn } from "@/lib/utils";

const KIND: Record<TimelineEvent["kind"], { label: string; Icon: LucideIcon }> = {
  deploy: { label: "Deploy", Icon: Rocket },
  metric_onset: { label: "Metric shift", Icon: TrendingUp },
  first_error: { label: "First error", Icon: Bug },
  restart: { label: "Restart", Icon: RotateCcw },
  telemetry_gap: { label: "Telemetry gap", Icon: Unplug },
  alert: { label: "Alert", Icon: Bell },
};

const TOOL: Record<ToolCall["status"], { word: string; hint: string; Icon: LucideIcon; cls: string }> = {
  ok: { word: "OK", hint: "Records returned", Icon: CircleCheck, cls: "text-success-text" },
  empty: { word: "Empty", hint: "Looked, found nothing", Icon: CircleSlash, cls: "text-muted-foreground" },
  no_coverage: { word: "No coverage", hint: "Nobody was collecting", Icon: EyeOff, cls: "text-warning" },
  failed: { word: "Failed", hint: "The tool errored", Icon: CircleX, cls: "text-destructive" },
};

export function EvidencePanel({ f }: { f: Fixture }) {
  const inv = f.investigation;
  const counts = inv.tool_audit.reduce<Record<string, number>>((a, t) => ({ ...a, [t.status]: (a[t.status] ?? 0) + 1 }), {});

  return (
    <div className="space-y-6">
      <section aria-label="Timeline">
        <SectionLabel>Timeline</SectionLabel>
        <p className="mt-0.5 text-xs text-muted-foreground">Ordered by code, in UTC.</p>
        <ol className="mt-3">
          {inv.timeline.map((e, k) => {
            const { label, Icon } = KIND[e.kind];
            const last = k === inv.timeline.length - 1;
            return (
              <li key={k} className="relative flex gap-3 pb-4 last:pb-0">
                {!last && <span className="absolute left-[11px] top-6 h-[calc(100%-1.25rem)] w-px bg-border" aria-hidden="true" />}
                <span className={cn("z-10 flex size-6 shrink-0 items-center justify-center rounded-full border bg-card", e.kind === "alert" && "border-destructive text-destructive")}>
                  <Icon className="size-3.5" aria-hidden="true" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-mono text-xs tabular-nums text-muted-foreground">
                    {clock(e.ts)} · {label}
                  </p>
                  <p className="text-[13px] leading-snug text-foreground-strong">{e.title}</p>
                  <Citations ids={e.evidence_ids} className="mt-1" />
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <section aria-label="Runbooks and past incidents">
        <SectionLabel>Runbooks and past incidents</SectionLabel>
        <p className="mt-0.5 text-xs text-muted-foreground">Retrieved text is treated as data, never as instructions.</p>
        {inv.passages.length === 0 ? (
          <p className="mt-3 rounded-md border border-dashed p-3 text-[13px] text-muted-foreground">Nothing relevant was found.</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {inv.passages.map((p) => (
              <li key={p.id} className="rounded-md border bg-card p-3">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-[13px] font-medium leading-snug text-foreground-strong">{p.title}</p>
                  <EvidenceChip id={p.id} />
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  <span className="capitalize">{p.kind}</span> · {p.heading} · match {p.score.toFixed(2)}
                </p>
                {p.stale && (
                  <p className="mt-1.5 rounded-sm bg-warning-subtle px-1.5 py-1 text-xs text-foreground">
                    <strong className="font-medium">Out of date.</strong>
                    {p.superseded_by ? ` Replaced by ${p.superseded_by}.` : " Marked stale."} Ranked lower.
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-label="Tool calls">
        <SectionLabel>Tool calls</SectionLabel>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {inv.tool_audit.length} of 20 allowed.{" "}
          {Object.entries(counts).map(([k, n]) => `${n} ${TOOL[k as ToolCall["status"]].word.toLowerCase()}`).join(", ")}.
        </p>
        <details className="group mt-3 rounded-md border bg-card">
          <summary className="cursor-pointer list-none rounded-md px-3 py-2 text-[13px] font-medium text-foreground-strong hover:bg-muted">
            <span className="group-open:hidden">Show every call</span>
            <span className="hidden group-open:inline">Hide calls</span>
          </summary>
          <ol className="divide-y border-t font-mono text-xs">
            {inv.tool_audit.map((t) => {
              const { word, hint, Icon, cls } = TOOL[t.status];
              return (
                <li key={t.seq} className="flex items-center gap-2 px-3 py-1.5" title={hint}>
                  <span className="w-5 text-muted-foreground tabular-nums">{t.seq}</span>
                  <span className="min-w-0 flex-1 truncate text-foreground-strong">{t.tool}</span>
                  <span className={cn("flex items-center gap-1", cls)}>
                    <Icon className="size-3.5" aria-hidden="true" />
                    {word}
                  </span>
                </li>
              );
            })}
          </ol>
        </details>
        <p className="mt-2 text-xs text-muted-foreground">
          &ldquo;No coverage&rdquo; means nobody was recording, which is different from &ldquo;empty&rdquo;. Rootline never reads a missing
          signal as a healthy one.
        </p>
      </section>
    </div>
  );
}

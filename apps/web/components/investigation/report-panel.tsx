"use client";

import { motion } from "motion/react";
import { CircleCheck, CircleHelp, CircleX, Search } from "lucide-react";
import type { ReactNode } from "react";
import { ConfidenceMeter } from "@/components/badges";
import { Citations } from "@/components/evidence/chip";
import { ActionCard, type Decision } from "@/components/investigation/approval";
import { Timeline } from "@/components/investigation/timeline";
import { SectionLabel } from "@/components/page";
import { changeLabel } from "@/lib/derive";
import { CATEGORY_LABEL } from "@/lib/format";
import type { Fixture, Hypothesis } from "@/lib/types";
import { cn } from "@/lib/utils";

const HYP: Record<Hypothesis["status"], { word: string; Icon: typeof CircleCheck; cls: string }> = {
  supported: { word: "Supported", Icon: CircleCheck, cls: "text-success-text" },
  refuted: { word: "Refuted", Icon: CircleX, cls: "text-destructive" },
  unsupported: { word: "Not supported", Icon: CircleHelp, cls: "text-muted-foreground" },
  inconclusive: { word: "Inconclusive", Icon: CircleHelp, cls: "text-warning" },
};

function Section({ title, hint, index, children }: { title: string; hint?: string; index: number; children: ReactNode }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22, delay: Math.min(index, 6) * 0.05, ease: "easeOut" }}
      aria-label={title}
    >
      <SectionLabel>{title}</SectionLabel>
      {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      <div className="mt-2.5">{children}</div>
    </motion.section>
  );
}

export function Verdict({ f }: { f: Fixture }) {
  const { decision, report } = f.investigation;
  const ok = decision.status === "conclusive";
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: "easeOut" }}
      className={cn("rounded-lg border p-4 sm:p-5", ok ? "bg-card" : "border-warning/40 bg-warning-subtle")}
    >
      <div className="flex items-start gap-3">
        {ok ? (
          <CircleCheck className="mt-0.5 size-5 shrink-0 text-success-text" aria-hidden="true" />
        ) : (
          <CircleHelp className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden="true" />
        )}
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground">
            {ok ? "Most likely cause" : "Result"}
          </p>
          <h2 className="mt-0.5 text-lg font-semibold leading-snug tracking-tight text-foreground-strong">
            {ok ? CATEGORY_LABEL[decision.category] ?? decision.category : "Inconclusive"}
          </h2>
          <p className="mt-1 text-sm text-foreground">{report.headline}</p>
        </div>
      </div>
      <div className="mt-4 flex flex-col gap-1 border-t pt-3">
        <ConfidenceMeter level={decision.confidence} />
        <p className="text-[13px] text-muted-foreground">{decision.confidence_reason}</p>
        {decision.culprit && (
          <p className="text-[13px] text-muted-foreground">
            Pointing at <span className="font-mono text-xs text-foreground-strong">{changeLabel(f, decision.culprit)}</span>
          </p>
        )}
      </div>
      {!ok && (
        <p className="mt-3 rounded-md bg-card/70 p-2.5 text-[13px] text-foreground">
          This is a valid outcome, not a failure. Rootline will not guess when the records cannot separate the possible
          causes. A tool that could not look is never reported as &ldquo;nothing wrong&rdquo;.
        </p>
      )}
    </motion.div>
  );
}

export function ReportPanel({
  f,
  decisions,
  onDecide,
}: {
  f: Fixture;
  decisions: Record<number, Decision>;
  onDecide: (index: number, d: Decision) => void;
}) {
  const inv = f.investigation;
  const r = inv.report;
  let i = 0;
  // The timeline already states these, so the list below holds only what it does not.
  const timed = new Set(inv.timeline.map((e) => e.title));
  const facts = r.facts.filter((c) => !timed.has(c.text));
  return (
    <div className="space-y-6">
      <Verdict f={f} />

      <Section index={i++} title="Suggested next steps" hint="Reads run freely. Anything that changes a system waits for an approver.">
        <ul className="space-y-2.5">
          {r.actions.map((a, k) => (
            <ActionCard key={k} action={a} decision={decisions[k]} onDecide={(d) => onDecide(k, d)} />
          ))}
        </ul>
      </Section>

      <Timeline f={f} />

      <Section index={i++} title="What the records add up to" hint="Computed by code from the records. Click a number to open its record.">
        <ul className="space-y-2.5">
          {facts.map((c, k) => (
            <li key={k} className="flex gap-2 text-sm text-foreground">
              <span className="mt-2 size-1 shrink-0 rounded-full bg-muted-foreground" aria-hidden="true" />
              <span>
                {c.text} <Citations ids={c.evidence_ids} />
              </span>
            </li>
          ))}
        </ul>
      </Section>


      <Section index={i++} title="Interpretation" hint="The only part a model may write. Every claim must cite a real record.">
        {r.interpretation.length === 0 ? (
          <p className="rounded-md border border-dashed p-3 text-[13px] text-muted-foreground">
            None offered. The evidence is too thin to support one, so Rootline writes nothing rather than guess.
          </p>
        ) : (
          <ul className="space-y-3">
            {r.interpretation.map((c, k) => (
              <li key={k} className="rounded-md border bg-card p-3">
                <p className="text-sm text-foreground-strong">{c.text}</p>
                <p className="mt-1.5 text-xs text-muted-foreground">
                  <span className="inline-block font-medium text-foreground first-letter:uppercase">{c.confidence} confidence.</span> {c.confidence_reason}
                </p>
                <div className="mt-2">
                  <Citations ids={c.evidence_ids} />
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {inv.hypotheses.length > 0 && (
        <Section index={i++} title="Hypotheses compared" hint="Each cause was tested against the records, including the ones that did not hold up.">
          <ul className="space-y-2">
            {inv.hypotheses.map((h, k) => {
              const { word, Icon, cls } = HYP[h.status];
              return (
                <li key={k} className="rounded-md border bg-card p-3">
                  <div className="flex items-start justify-between gap-3">
                    <p className="text-sm font-medium text-foreground-strong">{h.claim}</p>
                    <span className={cn("flex shrink-0 items-center gap-1 text-[13px] font-medium", cls)}>
                      <Icon className="size-4" aria-hidden="true" />
                      {word}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">{h.prediction}</p>
                  {h.supporting_ids.length > 0 && (
                    <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                      For <Citations ids={h.supporting_ids} />
                    </p>
                  )}
                  {h.contradicting_ids.length > 0 && (
                    <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                      Against <Citations ids={h.contradicting_ids} />
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
        </Section>
      )}

      {inv.ruled_out.length > 0 && (
        <Section index={i++} title="Looked guilty, set aside" hint="Candidates that fit the timing but not the evidence.">
          <ul className="space-y-2">
            {inv.ruled_out.map((x, k) => (
              <li key={k} className="rounded-md border border-dashed bg-card p-3">
                <p className="text-sm font-medium text-foreground-strong">{changeLabel(f, x.candidate)}</p>
                <p className="mt-1 text-[13px] text-foreground">{x.reason}</p>
                <div className="mt-2">
                  <Citations ids={x.evidence_ids} />
                </div>
              </li>
            ))}
          </ul>
        </Section>
      )}


      {r.unknowns.length > 0 && (
        <Section index={i++} title="What we do not know">
          <ul className="space-y-1.5">
            {r.unknowns.map((u, k) => (
              <li key={k} className="flex gap-2 text-[13px] text-foreground">
                <Search className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
                {u}
              </li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}

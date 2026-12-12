import { ArrowRight, Ban, BookLock, Calculator, FileSearch, ScrollText, ShieldCheck, Timer } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { PageContainer, PageHeader, SectionLabel } from "@/components/page";
import { buttonVariants } from "@/components/ui/button";
import { NODE_HINT, NODE_LABEL } from "@/lib/format";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "How it works" };

const RULES = [
  { Icon: Calculator, title: "Code does the arithmetic", body: "Time correlation, filtering and thresholds are computed by code. A model may only interpret what code has already found." },
  { Icon: FileSearch, title: "Every claim carries a record", body: "A sentence without an evidence ID, or with one that does not exist, is deleted before you see it." },
  { Icon: Ban, title: "Inconclusive is an answer", body: "When telemetry is missing, Rootline says so. A tool that could not look is never reported as “no issue found”." },
  { Icon: ShieldCheck, title: "Reads are free, writes need a person", body: "Anything that changes a system pauses for an approver, with a reason, and is written to an audit trail." },
  { Icon: BookLock, title: "Retrieved text is data", body: "Logs, tickets and runbooks are fenced off as untrusted. Nothing inside them can instruct the investigation." },
  { Icon: Timer, title: "A hard budget", body: "At most 8 model calls, 20 tool calls and 3 minutes per run. Out of time, model steps are skipped and the run says so." },
];

const STEPS = ["intake", "baseline", "plan", "gather", "retrieve", "hypothesise", "test", "gate", "report", "verify", "approve"];

const HONEST = [
  "This demo replays recorded runs of the real pipeline on synthetic incidents. No model was called, and no real system is touched.",
  "The rules-only path found the right cause in all 8 development scenarios, which were used to build the rules, so that is a regression result. Two more were written afterwards and run once: both were right, but two is far too few to claim an accuracy rate. The Evaluation page shows all of it.",
  "The role switcher is a demo aid, not authentication. The live API enforces roles server-side and rejects a viewer or responder who tries to approve.",
  "Approved actions run through a simulator. The code path that would run a real action is only reachable after an approval record exists.",
];

export default function AboutPage() {
  return (
    <PageContainer>
      <PageHeader
        kicker={<span>How it works</span>}
        title="A copilot that shows its working."
        description="Rootline is built around one idea: an investigation you cannot check is worse than no investigation."
      />

      <section aria-labelledby="rules" className="mb-10">
        <SectionLabel>
          <span id="rules">Six rules the code enforces</span>
        </SectionLabel>
        <ul className="mt-3 grid gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-2 lg:grid-cols-3">
          {RULES.map(({ Icon, title, body }) => (
            <li key={title} className="bg-card p-4">
              <Icon className="size-5 text-primary" aria-hidden="true" />
              <h3 className="mt-3 text-sm font-semibold text-foreground-strong">{title}</h3>
              <p className="mt-1 text-[13px] leading-relaxed text-muted-foreground">{body}</p>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="pipeline" className="mb-10">
        <SectionLabel>
          <span id="pipeline">The pipeline, step by step</span>
        </SectionLabel>
        <ol className="mt-3 divide-y rounded-lg border bg-card">
          {STEPS.map((n, i) => (
            <li key={n} className="flex items-baseline gap-3 px-4 py-2.5">
              <span className="w-5 font-mono text-xs tabular-nums text-muted-foreground">{i + 1}</span>
              <span className="w-32 shrink-0 text-[13px] font-medium text-foreground-strong">{NODE_LABEL[n]}</span>
              <span className="text-[13px] text-muted-foreground">{NODE_HINT[n]}</span>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="honest" className="mb-10 rounded-lg border bg-card p-5">
        <h2 id="honest" className="flex items-center gap-2 text-base font-semibold text-foreground-strong">
          <ScrollText className="size-4 text-primary" aria-hidden="true" />
          What is real, and what is not
        </h2>
        <ul className="mt-3 space-y-2">
          {HONEST.map((t) => (
            <li key={t} className="flex gap-2 text-[13px] leading-relaxed text-foreground">
              <span className="mt-2 size-1 shrink-0 rounded-full bg-muted-foreground" aria-hidden="true" />
              {t}
            </li>
          ))}
        </ul>
      </section>

      <Link href="/incidents/bad_deploy" className={cn(buttonVariants(), "gap-1.5")}>
        Open a recorded investigation
        <ArrowRight className="size-3.5" aria-hidden="true" />
      </Link>
    </PageContainer>
  );
}

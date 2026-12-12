import { ArrowRight, CircleHelp, ListChecks, MousePointerClick, Play } from "lucide-react";
import Link from "next/link";
import { IncidentList } from "@/components/inbox/incident-list";
import { PageContainer, PageHeader } from "@/components/page";
import { buttonVariants } from "@/components/ui/button";
import { getIndex } from "@/lib/data";
import { cn } from "@/lib/utils";

export default function HomePage() {
  const entries = getIndex();
  const found = entries.filter((e) => e.result.status === "conclusive").length;

  return (
    <PageContainer>
      <PageHeader
        kicker={<span>Replay demo · synthetic data</span>}
        title="Every conclusion traces back to a record."
        description="Rootline investigates production incidents from logs, metrics, traces and deploys, then shows the evidence behind each claim. It also says when the evidence is not enough."
      />

      <section aria-labelledby="start-heading" className="mb-8 overflow-hidden rounded-lg border bg-card">
        <div className="grid divide-y md:grid-cols-[1.1fr_1fr_1fr] md:divide-x md:divide-y-0">
          <div className="p-5">
            <h2 id="start-heading" className="text-xs font-medium uppercase tracking-wider text-primary">
              Start here
            </h2>
            <p className="mt-2 text-base font-semibold leading-snug text-foreground-strong">
              A checkout deploy, and a failing dependency that looks like one.
            </p>
            <p className="mt-1 text-[13px] text-muted-foreground">
              Compare scenario 1, where the deploy is guilty, with scenario 7, where it only looks guilty.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link href="/incidents/bad_deploy" className={cn(buttonVariants(), "gap-1.5")}>
                <Play className="size-3.5" aria-hidden="true" />
                Open scenario 1
              </Link>
              <Link href="/incidents/misleading_deploy" className={cn(buttonVariants({ variant: "outline" }), "gap-1.5")}>
                Scenario 7
                <ArrowRight className="size-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>
          <ol className="space-y-3 p-5 text-[13px]">
            <li className="flex gap-3">
              <ListChecks className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              <span>
                <strong className="font-medium text-foreground-strong">Run the investigation.</strong>{" "}
                <span className="text-muted-foreground">Watch each step and every tool call.</span>
              </span>
            </li>
            <li className="flex gap-3">
              <MousePointerClick className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              <span>
                <strong className="font-medium text-foreground-strong">Click a numbered citation.</strong>{" "}
                <span className="text-muted-foreground">The raw record opens.</span>
              </span>
            </li>
            <li className="flex gap-3">
              <CircleHelp className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              <span>
                <strong className="font-medium text-foreground-strong">Try scenario 8.</strong>{" "}
                <span className="text-muted-foreground">Telemetry is missing, so the right answer is inconclusive.</span>
              </span>
            </li>
          </ol>
          <dl className="grid grid-cols-3 content-center gap-4 p-5 md:grid-cols-1 md:gap-3">
            <div>
              <dt className="text-xs text-muted-foreground">Incidents</dt>
              <dd className="font-mono text-[28px] font-medium leading-none tabular-nums text-foreground-strong">{entries.length}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Cause found</dt>
              <dd className="font-mono text-[28px] font-medium leading-none tabular-nums text-foreground-strong">{found}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Inconclusive by design</dt>
              <dd className="font-mono text-[28px] font-medium leading-none tabular-nums text-foreground-strong">{entries.length - found}</dd>
            </div>
          </dl>
        </div>
      </section>

      <IncidentList entries={entries} />
    </PageContainer>
  );
}

import { CircleCheck, CircleHelp, Lock } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { ClaimInspector, type InspectorClaim } from "@/components/landing/claim-inspector";
import { ErrorChart } from "@/components/landing/error-chart";
import { buttonVariants } from "@/components/ui/button";
import { getFixture, getIndex } from "@/lib/data";
import { CATEGORY_LABEL } from "@/lib/format";
import { offsetLabel, plainTitle } from "@/lib/triage";
import type { Fixture } from "@/lib/types";

export const metadata: Metadata = { title: { absolute: "Rootline: find what broke, check every claim" } };

const START = "/incidents/bad_deploy";
const band = "mx-auto w-full max-w-6xl px-4 py-14 sm:px-6 lg:py-20";
const heading = "text-balance text-2xl font-semibold tracking-tight text-foreground-strong sm:text-3xl";
const lead = "mt-3 max-w-xl text-pretty text-[15px] leading-relaxed text-muted-foreground";
const textLink = "rounded-sm font-medium text-primary underline underline-offset-2";

async function run(slug: string): Promise<Fixture> {
  const f = await getFixture(slug);
  if (!f) throw new Error(`Missing recorded run: ${slug}`);
  return f;
}

function Start() {
  return (
    <Link href={START} className={buttonVariants({ size: "lg", className: "px-4" })}>
      Run an investigation
    </Link>
  );
}

export default async function LandingPage() {
  const [bad, misleading, blind] = await Promise.all([run("bad_deploy"), run("misleading_deploy"), run("missing_telemetry")]);
  const { report, timeline, tool_calls_used } = bad.investigation;
  const at = bad.incident.started_at;
  const deploy = bad.changes[0];
  const errors = bad.series.find((s) => s.service === bad.incident.service && s.metric === "error_rate");
  const claims: InspectorClaim[] = report.facts.slice(0, 4).map((c) => {
    // The metric and log records say more than a commit hash, so show those first.
    const id = c.evidence_ids.find((i) => i in bad.evidence) ?? c.evidence_ids[0];
    return { text: plainTitle(c.text), id, record: JSON.stringify(bad.evidence[id], null, 2) };
  });
  const setAside = misleading.investigation.ruled_out[0];
  const action = report.actions[0];
  const incidents = getIndex();

  return (
    <>
      <section className={band}>
        <h1 className="max-w-3xl text-balance text-4xl font-semibold leading-[1.05] tracking-tight text-foreground-strong sm:text-6xl">
          Find what broke. Check every claim.
        </h1>
        <p className="mt-5 max-w-xl text-pretty text-base leading-relaxed text-foreground">
          Rootline reads the logs, metrics and deploys behind an alert, names the likely cause, and links each sentence to the record it came from.
        </p>
        <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2">
          <Start />
          <span className="text-[13px] text-muted-foreground">A replay on made-up incidents. No sign-in.</span>
        </div>
        {errors && (
          <div className="mt-16">
            <ErrorChart points={errors.points} threshold={bad.incident.alert.threshold} alert={at} deploy={{ at: deploy.ts, label: `${deploy.service} ${deploy.version}` }} />
          </div>
        )}
      </section>

      <section aria-labelledby="records" className="border-t bg-card">
        <div className={band}>
          <h2 id="records" className={heading}>Open the record behind any sentence</h2>
          <p className={`${lead} mb-8`}>Pick a claim. A sentence that cites no record, or one that does not exist, is deleted before you see it.</p>
          <ClaimInspector claims={claims} />
        </div>
      </section>

      <section aria-labelledby="order" className={band}>
        <h2 id="order" className={heading}>Code puts events in order</h2>
        <p className={lead}>Times and thresholds are computed, not guessed. A model may only interpret what the code found.</p>
        <ol className="mt-8 border-l border-input">
          {timeline.map((e) => (
            <li key={e.ts + e.kind} className="grid gap-1 py-3 pl-5 sm:grid-cols-[10rem_1fr] sm:gap-6">
              <span className="font-mono text-sm tabular-nums text-muted-foreground">{offsetLabel(at, e.ts)}</span>
              <span className="min-w-0 break-words text-[15px] text-foreground-strong">{plainTitle(e.title)}</span>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="timing" className="border-t bg-card">
        <div className={`${band} grid gap-8 lg:grid-cols-2`}>
          <div>
            <h2 id="timing" className={heading}>A deploy just before the alert is not proof</h2>
            <p className={lead}>
              In one recorded incident, a release went out minutes before checkout failed. Rootline named {misleading.investigation.decision.culprit} instead, with{" "}
              {misleading.investigation.decision.confidence} confidence.
            </p>
            <p className="mt-4 text-sm">
              <Link href="/incidents/misleading_deploy" className={textLink}>See the deploy that only looks guilty</Link>
            </p>
          </div>
          <blockquote className="m-0 self-start rounded-lg border bg-background p-5">
            <p className="font-mono text-xs text-muted-foreground">Set aside: {setAside.candidate.replace("dep:", "").replace(":", " ")}</p>
            <p className="mt-2 text-[15px] leading-relaxed text-foreground-strong">{plainTitle(setAside.reason)}</p>
          </blockquote>
        </div>
      </section>

      <section aria-labelledby="unsure" className={band}>
        <CircleHelp className="size-8 text-warning" aria-hidden="true" />
        <h2 id="unsure" className="mt-4 max-w-3xl text-balance text-3xl font-semibold tracking-tight text-foreground-strong sm:text-5xl">
          Sometimes the honest answer is that it cannot tell
        </h2>
        <p className={lead}>In one incident the records cannot tell the causes apart, so Rootline says so, with {blind.investigation.decision.confidence} confidence. Missing data is never reported as healthy.</p>
        <p className="mt-4 text-sm">
          <Link href="/incidents/missing_telemetry" className={textLink}>Open the inconclusive incident</Link>
        </p>
      </section>

      <section aria-labelledby="approval" className="border-t bg-card">
        <div className={`${band} grid gap-8 lg:grid-cols-2`}>
          <div>
            <h2 id="approval" className={heading}>Nothing changes until a person says so</h2>
            <p className={lead}>Reading is free. Anything that changes a system waits for an approver, who has to write a reason, and lands on an audit trail.</p>
          </div>
          <div className="self-start rounded-lg border bg-background">
            <p className="flex items-start gap-2 border-b p-4 text-[15px] font-medium text-foreground-strong">
              <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              Waiting for an approver: {action.title}
            </p>
            <dl className="grid gap-3 p-4 text-sm">
              <div>
                <dt className="text-muted-foreground">Risk</dt>
                <dd className="m-0 text-foreground-strong">{action.risk}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground">How to undo it</dt>
                <dd className="m-0 text-foreground-strong">{action.rollback_path}</dd>
              </div>
            </dl>
          </div>
        </div>
      </section>

      <section aria-labelledby="limits" className={band}>
        <h2 id="limits" className={heading}>It works inside a hard budget</h2>
        <p className="mt-6 max-w-4xl text-pretty text-xl leading-relaxed text-foreground sm:text-2xl">
          At most <strong className="font-semibold text-foreground-strong">8 model calls</strong>,{" "}
          <strong className="font-semibold text-foreground-strong">20 tool calls</strong> and{" "}
          <strong className="font-semibold text-foreground-strong">3 minutes</strong> for each run. The bad deploy used {tool_calls_used} tool calls and no model at all.
        </p>
        <p className={lead}>Logs, tickets and runbooks are treated as untrusted data. Nothing written in them can instruct the investigation.</p>
      </section>

      <section aria-labelledby="try" className="border-t bg-card">
        <div className={band}>
          <h2 id="try" className={`${heading} mb-6`}>Eight incidents to try</h2>
          <ul className="divide-y border-y">
            {incidents.map((i) => {
              const sure = i.result.status === "conclusive";
              const Icon = sure ? CircleCheck : CircleHelp;
              return (
                <li key={i.slug}>
                  <Link href={`/incidents/${i.slug}`} className="grid gap-1 py-3 hover:bg-accent sm:grid-cols-[1fr_20rem] sm:gap-6 sm:px-2">
                    <span className="text-[15px] font-medium text-foreground-strong">{i.title}</span>
                    <span className="flex items-center gap-2 text-sm text-muted-foreground">
                      <Icon className={sure ? "size-4 text-success-text" : "size-4 text-warning"} aria-hidden="true" />
                      {CATEGORY_LABEL[i.result.category] ?? i.result.category}, {i.result.confidence} confidence
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <section aria-labelledby="honest" className={band}>
        <h2 id="honest" className={heading}>What this demo is, and is not</h2>
        <p className={lead}>
          It replays recorded runs of the real pipeline on synthetic incidents. No model was called and no real system is touched. The rules were built
          on these eight, so getting them right is not an accuracy rate. <Link href="/evaluation" className={textLink}>Read the evaluation</Link>.
        </p>
        <div className="mt-8">
          <Start />
        </div>
      </section>
    </>
  );
}

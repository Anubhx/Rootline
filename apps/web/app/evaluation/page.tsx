import { CircleCheck, CircleX, Info, TriangleAlert } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import report from "@/data/eval.json";
import { PageContainer, PageHeader } from "@/components/page";
import { CATEGORY_LABEL } from "@/lib/format";
import type { EvalGroup, EvalReport, EvalRow } from "@/lib/types";

export const metadata: Metadata = { title: "Evaluation" };

const data = report as unknown as EvalReport;

const label = (c: string, inconclusive = false) => (inconclusive ? "Inconclusive" : (CATEGORY_LABEL[c] ?? c.replaceAll("_", " ")));

function Verdict({ ok }: { ok: boolean }) {
  const Icon = ok ? CircleCheck : CircleX;
  return (
    <span className={`inline-flex items-center gap-1 text-[13px] font-medium ${ok ? "text-success-text" : "text-destructive"}`}>
      <Icon className="size-4" aria-hidden="true" />
      {ok ? "Correct" : "Wrong"}
    </span>
  );
}

function Stat({ name, value, of }: { name: string; value: number; of: number }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{name}</dt>
      <dd className="font-mono text-2xl font-medium leading-tight tabular-nums text-foreground-strong">
        {value}
        <span className="text-base text-muted-foreground"> / {of}</span>
      </dd>
    </div>
  );
}

function Group({ id, title, note, g, linkRows }: { id: string; title: string; note: string; g: EvalGroup; linkRows: boolean }) {
  const s = g.summary;
  const name = (r: EvalRow) => (linkRows ? <Link href={`/incidents/${r.slug}`} className="font-medium text-foreground-strong underline-offset-2 hover:underline">{r.slug}</Link> : <span className="font-medium text-foreground-strong">{r.slug}</span>);
  return (
    <section aria-labelledby={id} className="mb-10">
      <h2 id={id} className="text-lg font-semibold tracking-tight text-foreground-strong">{title}</h2>
      <p className="mt-1 flex max-w-3xl items-start gap-2 text-[13px] text-muted-foreground">
        <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {note}
      </p>
      <dl className="mt-4 grid grid-cols-2 gap-4 rounded-lg border bg-card p-4 sm:grid-cols-4">
        <Stat name="Cause category" value={s.category.correct} of={s.category.of} />
        <Stat name="Culprit" value={s.culprit.correct} of={s.culprit.of} />
        <Stat name="Runbook ranked first" value={s.runbook_first.correct} of={s.runbook_first.of} />
        <Stat name="Conclusive and wrong" value={s.wrong_and_conclusive} of={s.scenarios} />
      </dl>
      <p className="mt-2 text-xs text-muted-foreground">
        Evidence recall: {s.mean_key_record_recall} when the exact record must match, {s.mean_key_series_recall} when the right
        metric series is enough. Decoys blamed: {s.decoys_blamed}. Model calls: {s.model_calls}.
      </p>

      <div className="mt-4 hidden overflow-hidden rounded-lg border bg-card md:block">
        <table className="w-full border-collapse text-[13px]">
          <caption className="sr-only">{title}: result per scenario</caption>
          <thead>
            <tr className="h-9 border-b bg-muted/60 text-left text-xs font-medium text-muted-foreground">
              <th scope="col" className="w-10 pl-4 font-medium">#</th>
              <th scope="col" className="font-medium">Scenario</th>
              <th scope="col" className="font-medium">True cause</th>
              <th scope="col" className="font-medium">Rootline said</th>
              <th scope="col" className="font-medium">Category</th>
              <th scope="col" className="pr-4 text-right font-medium">Series recall</th>
            </tr>
          </thead>
          <tbody>
            {g.scenarios.map((r) => (
              <tr key={r.slug} className="h-11 border-b last:border-0">
                <td className="pl-4 font-mono text-xs text-muted-foreground">{r.number}</td>
                <td className="font-mono text-xs">{name(r)}</td>
                <td>{label(r.truth.category, r.truth.inconclusive)}</td>
                <td>
                  {label(r.answer.category, r.answer.status === "inconclusive")}
                  <span className="text-muted-foreground"> · {r.answer.confidence}</span>
                </td>
                <td><Verdict ok={r.category_correct} /></td>
                <td className="pr-4 text-right font-mono text-xs tabular-nums">{r.key_series_recall === null ? "n/a" : r.key_series_recall.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="mt-4 grid gap-2 md:hidden">
        {g.scenarios.map((r) => (
          <li key={r.slug} className="rounded-lg border bg-card p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-xs">{name(r)}</span>
              <Verdict ok={r.category_correct} />
            </div>
            <dl className="mt-2 grid grid-cols-[6.5rem_1fr] gap-y-1 text-[13px]">
              <dt className="text-muted-foreground">True cause</dt>
              <dd>{label(r.truth.category, r.truth.inconclusive)}</dd>
              <dt className="text-muted-foreground">Rootline said</dt>
              <dd>{label(r.answer.category, r.answer.status === "inconclusive")} · {r.answer.confidence}</dd>
              <dt className="text-muted-foreground">Series recall</dt>
              <dd className="font-mono text-xs">{r.key_series_recall === null ? "n/a" : r.key_series_recall.toFixed(2)}</dd>
            </dl>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function EvaluationPage() {
  return (
    <PageContainer>
      <PageHeader
        kicker={<span>Measured by code, not by a model</span>}
        title="How well does it work?"
        description="Every scenario has a known cause that the investigation never sees. Code compares its answer to that truth. Nothing is judged by a model, and no model was called."
      />
      <p role="note" className="mb-8 flex items-start gap-2 rounded-lg border border-warning/40 bg-warning-subtle p-3 text-[13px] text-foreground">
        <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
        <span>
          <strong className="font-medium">Read these numbers carefully.</strong> They come from ten synthetic scenarios and the rules-only path. They show the
          pipeline behaves as designed, not that it will find the cause of a real production incident.
        </span>
      </p>
      <Group
        id="dev"
        title="Development scenarios (1 to 8)"
        note="Used to build the rules, so a perfect score here is a regression check. It would be alarming if it were anything else."
        g={data.development}
        linkRows
      />
      <Group
        id="held"
        title="Held-out scenarios (9 and 10)"
        note="Written after the rules were frozen, run once, and not tuned afterwards. Two scenarios is far too few to claim an accuracy rate; they are a first honest check, and the next step is many more."
        g={data.held_out}
        linkRows={false}
      />
    </PageContainer>
  );
}

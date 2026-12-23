import { ChevronLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { SeverityBadge } from "@/components/badges";
import { TimelineChart } from "@/components/charts/timeline-chart";
import { PageContainer, PageHeader, SectionLabel } from "@/components/page";
import { ChangesList } from "@/components/workspace/changes-list";
import { ServiceMap } from "@/components/workspace/service-map";
import { StartButton } from "@/components/workspace/start-button";
import { orderedSeries } from "@/lib/derive";
import { getFixture, SLUGS } from "@/lib/data";
import { dateTime, metricLabel, metricValue } from "@/lib/format";
import { lastChangeBefore, offsetLabel, peakOfAlertMetric } from "@/lib/triage";

export function generateStaticParams() {
  return SLUGS.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const f = await getFixture((await params).slug);
  return { title: f ? f.title : "Incident" };
}

export default async function IncidentPage({ params }: { params: Promise<{ slug: string }> }) {
  const f = await getFixture((await params).slug);
  if (!f) notFound();
  const { incident } = f;
  const peak = peakOfAlertMetric(f);
  const change = lastChangeBefore(f.changes, incident.started_at);
  const { metric, threshold } = incident.alert;
  const facts = [
    {
      term: `Peak ${metricLabel(metric).toLowerCase()}`,
      value: peak === null ? "No data" : metricValue(metric, peak),
      note: `Alerts above ${metricValue(metric, threshold)}`,
    },
    {
      term: "Last change before alert",
      value: change ? `${change.service} ${change.version}` : "None in window",
      note: change ? offsetLabel(incident.started_at, change.ts) : "Nothing was deployed in the hour",
    },
    {
      term: "Owner",
      value: f.services.find((s) => s.name === incident.service)?.owner ?? "Unknown",
      note: incident.alert.id,
    },
  ];

  return (
    <PageContainer wide>
      <Link href="/incidents" className="mb-3 inline-flex items-center gap-1 rounded-sm text-[13px] text-muted-foreground hover:text-foreground-strong">
        <ChevronLeft className="size-4" aria-hidden="true" />
        All incidents
      </Link>
      <PageHeader
        kicker={
          <>
            <SeverityBadge severity={incident.severity} />
            <span>{incident.service}</span>
            <span>{dateTime(incident.started_at)}</span>
          </>
        }
        title={f.title}
        description={incident.summary}
        actions={<StartButton slug={f.slug} />}
      />

      <dl className="mb-6 grid gap-x-8 gap-y-4 border-y py-4 sm:grid-cols-3">
        {facts.map((x) => (
          <div key={x.term} className="min-w-0">
            <dt className="text-xs text-muted-foreground">{x.term}</dt>
            <dd className="mt-1 text-base font-semibold tabular-nums text-foreground-strong">{x.value}</dd>
            <dd className="break-all text-xs text-muted-foreground">{x.note}</dd>
          </div>
        ))}
      </dl>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0 space-y-6">
          <section aria-labelledby="signals" className="rounded-lg border bg-card">
            <div className="border-b px-4 py-3">
              <SectionLabel>
                <span id="signals">Signals before the alert</span>
              </SectionLabel>
              <p className="mt-0.5 text-[13px] text-muted-foreground">
                The hour leading up to the alert. Dashed lines are deploys; the red line is when the alert fired.
              </p>
            </div>
            <div className="p-4">
              <TimelineChart
                series={orderedSeries(f)}
                changes={f.changes}
                alertTs={incident.started_at}
                windowStart={f.window.start}
                threshold={{ metric: incident.alert.metric, value: incident.alert.threshold }}
                onsets={[]}
              />
            </div>
          </section>

          <section aria-labelledby="changes" className="rounded-lg border bg-card">
            <div className="border-b px-4 py-3">
              <SectionLabel>
                <span id="changes">Changes in the window</span>
              </SectionLabel>
            </div>
            <ChangesList f={f} />
          </section>
        </div>

        <aside className="min-w-0 space-y-4">
          <section aria-labelledby="map" className="rounded-lg border bg-card">
            <div className="border-b px-4 py-3">
              <SectionLabel>
                <span id="map">Service map</span>
              </SectionLabel>
              <p className="mt-0.5 text-[13px] text-muted-foreground">Arrows point from a caller to what it depends on.</p>
            </div>
            <div className="p-4">
              <ServiceMap f={f} />
            </div>
          </section>

        </aside>
      </div>
    </PageContainer>
  );
}

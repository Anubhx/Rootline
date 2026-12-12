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
import { dateTime } from "@/lib/format";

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

  return (
    <PageContainer wide>
      <Link href="/" className="mb-3 inline-flex items-center gap-1 rounded-sm text-[13px] text-muted-foreground hover:text-foreground-strong">
        <ChevronLeft className="size-4" aria-hidden="true" />
        All incidents
      </Link>
      <PageHeader
        kicker={
          <>
            <SeverityBadge severity={incident.severity} />
            <span>#{f.number}</span>
            <span>{incident.service}</span>
            <span>{dateTime(incident.started_at)}</span>
          </>
        }
        title={f.title}
        description={incident.summary}
        actions={<StartButton slug={f.slug} />}
      />

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0 space-y-4">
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

          <section aria-labelledby="alert" className="rounded-lg border bg-card p-4">
            <SectionLabel>
              <span id="alert">Alert</span>
            </SectionLabel>
            <dl className="mt-3 grid grid-cols-[6rem_1fr] gap-y-2 text-[13px]">
              <dt className="text-muted-foreground">Rule</dt>
              <dd className="font-mono text-xs text-foreground-strong">
                {incident.alert.metric} &gt; {incident.alert.threshold}
              </dd>
              <dt className="text-muted-foreground">Service</dt>
              <dd className="font-mono text-xs text-foreground-strong">{incident.service}</dd>
              <dt className="text-muted-foreground">Owner</dt>
              <dd className="text-foreground-strong">{f.services.find((s) => s.name === incident.service)?.owner ?? "Unknown"}</dd>
              <dt className="text-muted-foreground">Alert ID</dt>
              <dd className="break-all font-mono text-xs text-foreground-strong">{incident.alert.id}</dd>
            </dl>
          </section>
        </aside>
      </div>
    </PageContainer>
  );
}

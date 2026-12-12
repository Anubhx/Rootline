import { PlugZap } from "lucide-react";
import type { Metadata } from "next";
import { connection } from "next/server";
import { Suspense } from "react";
import { PageContainer, PageHeader } from "@/components/page";
import { HealthPanel } from "@/components/status/health-panel";
import { fetchHealth } from "@/lib/health";

export const metadata: Metadata = { title: "Health" };

/** Read at request time. Without connection() the value would be frozen at build time. */
async function Live() {
  await connection();
  const apiUrl = process.env.API_URL;
  if (!apiUrl) {
    // The public replay demo has no API. Say so, rather than showing a red error that is not one.
    return (
      <section aria-labelledby="demo-heading" className="rounded-lg border bg-card p-4">
        <div className="flex items-start gap-3">
          <PlugZap className="mt-0.5 size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
          <div>
            <h2 id="demo-heading" className="text-base font-semibold text-foreground-strong">
              No API connected
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              This is the replay demo: it serves recorded investigations from static files, so there is no API or
              database to check. Run the full stack with Docker Compose to see live readiness here.
            </p>
          </div>
        </div>
      </section>
    );
  }
  return <HealthPanel view={await fetchHealth(apiUrl)} />;
}

function Loading() {
  return (
    <div role="status" aria-live="polite" className="rounded-lg border bg-card p-4 text-sm text-muted-foreground">
      Checking the API and database...
    </div>
  );
}

export default function HealthPage() {
  return (
    <PageContainer className="max-w-3xl">
      <PageHeader title="Health" description="Service readiness, checked on every visit and never cached." />
      <Suspense fallback={<Loading />}>
        <Live />
      </Suspense>
    </PageContainer>
  );
}

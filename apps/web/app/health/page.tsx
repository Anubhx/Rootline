import type { Metadata } from "next";
import { Suspense } from "react";
import { HealthPanel } from "@/components/status/health-panel";
import { fetchHealth } from "@/lib/health";

export const metadata: Metadata = { title: "Health" };

const API_URL = process.env.API_URL ?? "http://localhost:8000";

async function Live() {
  return <HealthPanel view={await fetchHealth(API_URL)} />;
}

function Loading() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="rounded-lg border bg-card p-4 text-sm text-muted-foreground"
    >
      Checking the API and database...
    </div>
  );
}

export default function HealthPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-xl font-semibold text-foreground-strong">Health</h1>
      <p className="mb-6 text-sm text-muted-foreground">
        Live readiness from the API. Reloaded on every visit, never cached.
      </p>
      <Suspense fallback={<Loading />}>
        <Live />
      </Suspense>
    </div>
  );
}

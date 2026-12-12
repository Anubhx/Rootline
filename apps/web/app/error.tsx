"use client";

import { TriangleAlert } from "lucide-react";
import { PageContainer } from "@/components/page";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <PageContainer className="max-w-xl">
      <div role="alert" className="rounded-lg border border-destructive/40 bg-critical-subtle p-6">
        <TriangleAlert className="size-5 text-destructive" aria-hidden="true" />
        <h1 className="mt-2 text-lg font-semibold text-foreground-strong">Something went wrong</h1>
        <p className="mt-1 text-sm text-foreground">
          The page could not be shown. This is an error in Rootline, not a finding about your system.
        </p>
        {error.digest && <p className="mt-2 font-mono text-xs text-muted-foreground">Reference {error.digest}</p>}
        <Button onClick={reset} className="mt-4">
          Try again
        </Button>
      </div>
    </PageContainer>
  );
}

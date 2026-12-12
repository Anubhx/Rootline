import { Inbox } from "lucide-react";

export default function HomePage() {
  // Empty state. The incident inbox lands in Phase 5; there is no data model yet (Phase 1).
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-xl font-semibold text-foreground-strong">Incidents</h1>
      <section className="mt-6 rounded-lg border bg-card p-6" aria-labelledby="empty-heading">
        <Inbox className="size-5 text-muted-foreground" aria-hidden="true" />
        <h2 id="empty-heading" className="mt-2 text-base font-semibold text-foreground-strong">
          No incidents yet
        </h2>
        <p className="text-sm text-muted-foreground">
          Seeded scenarios and the incident inbox arrive in later phases. Check the Health page to
          confirm the stack is up.
        </p>
      </section>
    </div>
  );
}

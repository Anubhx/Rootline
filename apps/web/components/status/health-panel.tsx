import { CircleAlert, CircleCheck, CircleHelp, Inbox, TriangleAlert, type LucideIcon } from "lucide-react";
import { StatusBadge } from "@/components/status/status-badge";
import type { HealthView } from "@/lib/health";

type Copy = { title: string; body: string; Icon: LucideIcon; tone: string; alert?: boolean };

const COPY: Record<HealthView["kind"], Copy> = {
  ok: {
    title: "All checks passed",
    body: "The API, database and pgvector extension each answered.",
    Icon: CircleCheck,
    tone: "text-success-text",
  },
  failing: {
    title: "A check is failing",
    body: "At least one dependency reported a failure. Details are below.",
    Icon: CircleAlert,
    tone: "text-destructive",
    alert: true,
  },
  partial: {
    title: "Partly verified",
    body: "Some checks passed and others could not be answered. Treat the unanswered ones as not verified.",
    Icon: TriangleAlert,
    tone: "text-warning",
  },
  inconclusive: {
    title: "Inconclusive",
    body: "No check could be answered, so nothing is verified. This is not a pass.",
    Icon: CircleHelp,
    tone: "text-warning",
  },
  empty: {
    title: "No checks reported",
    body: "The API answered but listed no checks, so there is nothing to verify.",
    Icon: Inbox,
    tone: "text-muted-foreground",
  },
  error: {
    title: "Could not reach the API",
    body: "The request failed or returned something unreadable. Health is unknown, not good.",
    Icon: CircleAlert,
    tone: "text-destructive",
    alert: true,
  },
};

export function HealthPanel({ view }: { view: HealthView }) {
  const copy = COPY[view.kind];
  const { Icon } = copy;
  const checks = "checks" in view ? Object.entries(view.checks) : [];

  return (
    <section
      aria-labelledby="health-heading"
      role={copy.alert ? "alert" : undefined}
      className="rounded-lg border bg-card text-card-foreground"
    >
      <div className="flex items-start gap-3 p-4">
        <Icon className={`mt-0.5 size-5 shrink-0 ${copy.tone}`} aria-hidden="true" />
        <div>
          <h2 id="health-heading" className="text-base font-semibold text-foreground-strong">
            {copy.title}
          </h2>
          <p className="text-sm text-muted-foreground">{copy.body}</p>
          {view.kind === "error" && (
            <p className="mt-1 font-mono text-xs text-muted-foreground">{view.reason}</p>
          )}
        </div>
      </div>
      {checks.length > 0 && (
        <ul className="divide-y border-t">
          {checks.map(([name, check]) => (
            <li key={name} className="flex h-9 items-center justify-between gap-4 px-4 text-[13px]">
              <span className="font-mono text-foreground-strong">{name}</span>
              <span className="flex items-center gap-4">
                <span className="text-muted-foreground">{check.detail}</span>
                <StatusBadge state={check.state} />
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

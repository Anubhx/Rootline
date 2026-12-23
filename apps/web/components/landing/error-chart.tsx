/** Checkout's recorded error rate, with the deploy and the alert marked on the same axis. */
export function ErrorChart({
  points,
  threshold,
  deploy,
  alert,
}: {
  points: [string, number][];
  threshold: number;
  deploy: { at: string; label: string };
  alert: string;
}) {
  const start = Date.parse(points[0][0]);
  const span = Date.parse(alert) - start;
  const top = Math.max(...points.map(([, v]) => v)) * 1.12;
  const x = (ts: string) => ((Date.parse(ts) - start) / span) * 100;
  const y = (v: number) => 100 - (v / top) * 100;
  const line = points.map(([ts, v]) => `${x(ts).toFixed(2)},${y(v).toFixed(2)}`).join(" ");
  const peak = Math.round(Math.max(...points.map(([, v]) => v)) * 100);

  return (
    <figure className="m-0">
      <div
        role="img"
        aria-label={`Checkout error rate stayed under 1% for most of the hour, then rose to ${peak}% just after ${deploy.label} was deployed.`}
        className="relative h-56 border-b border-input sm:h-80"
      >
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible" aria-hidden="true">
          <line x1="0" x2="100" y1={y(threshold)} y2={y(threshold)} stroke="var(--destructive)" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
          <line x1={x(deploy.at)} x2={x(deploy.at)} y1="0" y2="100" stroke="var(--primary)" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
          <line x1="100" x2="100" y1="0" y2="100" stroke="var(--destructive)" vectorEffect="non-scaling-stroke" />
          <polyline points={line} fill="none" stroke="var(--foreground-strong)" strokeWidth="2" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        </svg>
        <span className="absolute left-0 -translate-y-full pb-1 font-mono text-xs text-critical-text" style={{ top: `${y(threshold)}%` }}>
          alert line {Math.round(threshold * 100)}%
        </span>
        <span className="absolute top-0 -translate-x-full pr-2 text-right font-mono text-xs text-primary" style={{ left: `${x(deploy.at)}%` }}>
          {deploy.label}
        </span>
        <span className="absolute -top-6 right-0 font-mono text-xs text-critical-text">{peak}% at alert</span>
      </div>
      <figcaption className="mt-2 text-xs text-muted-foreground">
        Checkout error rate in the hour before the alert. From a recorded run on synthetic data.
      </figcaption>
    </figure>
  );
}

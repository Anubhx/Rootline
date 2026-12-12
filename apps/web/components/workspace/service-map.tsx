import type { Fixture } from "@/lib/types";

type State = "failing" | "healthy" | "nodata" | "unexamined";
const W = 360;
const NODE_W = 132;
const NODE_H = 46;

const WORD: Record<State, string> = { failing: "Failing", healthy: "Healthy", nodata: "No data", unexamined: "Not examined" };

/** Who calls whom, with the state each examined service was found in. */
export function ServiceMap({ f }: { f: Fixture }) {
  const alertSvc = f.incident.service;
  const examined = new Set([alertSvc, ...(f.services.find((s) => s.name === alertSvc)?.dependencies ?? [])]);
  const failing = new Set(f.investigation.timeline.filter((e) => e.kind === "metric_onset" && e.title.includes("error_rate")).map((e) => e.service));
  const blind = f.investigation.blind;
  const culprit = f.investigation.decision.culprit;

  const stateOf = (name: string): State => {
    if (blind && name === alertSvc) return "nodata";
    if (!examined.has(name)) return "unexamined";
    return failing.has(name) || (culprit === name && f.investigation.decision.status === "conclusive") ? "failing" : "healthy";
  };

  const callers = f.services.filter((s) => s.dependencies.length > 0);
  const leaves = f.services.filter((s) => s.dependencies.length === 0);
  const colX = [10, W - NODE_W - 10];
  const gap = 18;
  const place = (list: typeof callers, col: number) =>
    Object.fromEntries(list.map((s, i) => [s.name, { x: colX[col], y: 10 + i * (NODE_H + gap) }]));
  const pos = { ...place(callers, 0), ...place(leaves, 1) } as Record<string, { x: number; y: number }>;
  const height = 10 + Math.max(callers.length, leaves.length) * (NODE_H + gap) - gap + 10;

  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${height}`} className="w-full" role="img" aria-label={`Service map. ${f.services.map((s) => `${s.name}: ${WORD[stateOf(s.name)]}`).join(", ")}.`}>
        <defs>
          <marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
            <path d="M0 0 L8 4 L0 8 z" className="fill-muted-foreground" />
          </marker>
        </defs>
        {f.services.flatMap((s) =>
          s.dependencies.map((d) => {
            const a = pos[s.name];
            const b = pos[d];
            const hot = stateOf(d) === "failing" && examined.has(s.name);
            return (
              <path
                key={`${s.name}-${d}`}
                d={`M${a.x + NODE_W},${a.y + NODE_H / 2} C${a.x + NODE_W + 40},${a.y + NODE_H / 2} ${b.x - 40},${b.y + NODE_H / 2} ${b.x - 2},${b.y + NODE_H / 2}`}
                fill="none"
                className={hot ? "stroke-destructive" : "stroke-muted-foreground/50"}
                strokeWidth={hot ? 1.75 : 1.25}
                markerEnd="url(#arrow)"
              />
            );
          }),
        )}
        {f.services.map((s) => {
          const p = pos[s.name];
          const st = stateOf(s.name);
          return (
            <g key={s.name} transform={`translate(${p.x},${p.y})`}>
              <rect
                width={NODE_W}
                height={NODE_H}
                rx="6"
                className={`${st === "failing" ? "fill-critical-subtle stroke-destructive" : st === "nodata" ? "fill-warning-subtle stroke-warning" : "fill-card stroke-border"}`}
                strokeWidth={st === "failing" || st === "nodata" ? 1.5 : 1}
                strokeDasharray={st === "unexamined" ? "3 3" : undefined}
              />
              <text x="10" y="20" className="fill-foreground-strong font-mono text-[13px] font-medium">
                {s.name}
              </text>
              <text x="10" y="36" className={`text-[12px] ${st === "failing" ? "fill-destructive" : st === "nodata" ? "fill-warning" : st === "healthy" ? "fill-success-text" : "fill-muted-foreground"}`}>
                {st === "failing" ? "▲ " : st === "healthy" ? "● " : st === "nodata" ? "? " : "○ "}
                {WORD[st]}
              </text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

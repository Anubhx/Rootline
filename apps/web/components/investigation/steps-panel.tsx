import { CircleCheck, CircleDashed, LoaderCircle, UserRound } from "lucide-react";
import { NODE_HINT, NODE_LABEL } from "@/lib/format";
import type { Fixture, RunEvent } from "@/lib/types";
import { cn } from "@/lib/utils";

const ORDER = ["intake", "baseline", "plan", "gather", "retrieve", "hypothesise", "test", "gate", "report", "verify", "approve"];

type State = "waiting" | "running" | "done";

function nodeStates(events: RunEvent[], shown: number, done: boolean) {
  const seen = events.slice(0, shown);
  const started = seen.filter((e) => e.type === "node_started").map((e) => e.node);
  const last = started[started.length - 1];
  const states: Record<string, { state: State; tools: number; records: number }> = {};
  for (const n of ORDER) {
    const isStarted = started.includes(n);
    states[n] = {
      state: !isStarted ? "waiting" : n === last && !done ? "running" : "done",
      tools: seen.filter((e) => e.type === "tool_finished" && e.node === n).length,
      records: seen.filter((e) => e.type === "evidence_added" && e.node === n).reduce((a, e) => a + (e.count ?? 0), 0),
    };
  }
  return states;
}

const WORD: Record<State, string> = { waiting: "Waiting", running: "Running", done: "Done" };

export function StepsPanel({ f, shown, done }: { f: Fixture; shown: number; done: boolean }) {
  const inv = f.investigation;
  const states = nodeStates(inv.events, shown, done);
  const awaiting = inv.status === "awaiting_approval";

  return (
    <div className="space-y-5">
      <ol aria-label="Investigation steps" className="relative space-y-0.5">
        {ORDER.map((n) => {
          const s = states[n];
          const isApprove = n === "approve";
          const Icon = s.state === "done" ? CircleCheck : s.state === "running" ? LoaderCircle : CircleDashed;
          return (
            <li key={n} className="flex gap-2.5 rounded-md px-2 py-1.5" aria-current={s.state === "running" ? "step" : undefined}>
              <Icon
                className={cn(
                  "mt-0.5 size-4 shrink-0",
                  s.state === "done" && "text-success-text",
                  s.state === "running" && "animate-spin text-primary motion-reduce:animate-none",
                  s.state === "waiting" && "text-muted-foreground",
                )}
                aria-hidden="true"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <span className={cn("text-[13px] font-medium", s.state === "waiting" ? "text-muted-foreground" : "text-foreground-strong")}>
                    {NODE_LABEL[n]}
                  </span>
                  <span className="shrink-0 text-xs text-muted-foreground">
                    {isApprove && s.state === "done" ? (awaiting ? "Needs a human" : "Not needed") : WORD[s.state]}
                  </span>
                </div>
                <p className="text-xs leading-snug text-muted-foreground">{NODE_HINT[n]}</p>
                {s.state !== "waiting" && (s.tools > 0 || s.records > 0) && (
                  <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                    {s.tools > 0 && `${s.tools} tool call${s.tools === 1 ? "" : "s"}`}
                    {s.tools > 0 && s.records > 0 && " · "}
                    {s.records > 0 && `${s.records.toLocaleString("en-US")} records`}
                  </p>
                )}
              </div>
            </li>
          );
        })}
      </ol>

      <dl className="grid grid-cols-2 gap-2 border-t pt-4">
        <Budget label="Tool calls" used={inv.events.slice(0, shown).filter((e) => e.type === "tool_finished").length} max={20} />
        <Budget label="Model calls" used={inv.llm.calls_used} max={8} />
      </dl>
      <p className="flex items-start gap-1.5 text-xs leading-relaxed text-muted-foreground">
        <UserRound className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        This is the rules-only path: no model was called, so every number comes from code. A model, when enabled, only
        interprets what code has already found.
      </p>
    </div>
  );
}

function Budget({ label, used, max }: { label: string; used: number; max: number }) {
  return (
    <div className="rounded-md border bg-background p-2.5">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 font-mono text-sm tabular-nums text-foreground-strong">
        {used}
        <span className="text-muted-foreground"> / {max}</span>
      </dd>
      <div className="mt-1.5 h-1 rounded-full bg-border" aria-hidden="true">
        <div className="h-full rounded-full bg-primary transition-[width] duration-300" style={{ width: `${Math.min(100, (used / max) * 100)}%` }} />
      </div>
    </div>
  );
}

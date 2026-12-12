import { CircleCheck, CircleHelp, Info, OctagonAlert, TriangleAlert } from "lucide-react";
import { CATEGORY_LABEL, CONFIDENCE_LEVEL } from "@/lib/format";
import type { Confidence, ReportStatus, Severity } from "@/lib/types";
import { cn } from "@/lib/utils";

const SEV = {
  SEV1: { Icon: OctagonAlert, cls: "bg-critical-subtle text-critical-text" },
  SEV2: { Icon: TriangleAlert, cls: "bg-warning-subtle text-warning" },
  SEV3: { Icon: Info, cls: "bg-muted text-muted-foreground" },
} as const;

/** Severity is an icon plus the word, never colour alone. */
export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const { Icon, cls } = SEV[severity];
  return (
    <span className={cn("inline-flex h-6 items-center gap-1 rounded-md px-1.5 font-mono text-xs font-medium", cls, className)}>
      <Icon className="size-3.5" aria-hidden="true" />
      {severity}
    </span>
  );
}

export function ResultBadge({ status, category }: { status: ReportStatus; category: string }) {
  const ok = status === "conclusive";
  const Icon = ok ? CircleCheck : CircleHelp;
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-[13px] font-medium", ok ? "text-success-text" : "text-warning")}>
      <Icon className="size-4 shrink-0" aria-hidden="true" />
      {ok ? CATEGORY_LABEL[category] ?? category : "Inconclusive"}
    </span>
  );
}

const LEVEL_WORD: Record<Confidence, string> = { low: "Low", medium: "Medium", high: "High" };

/** Three pips and a word. A model percentage would imply precision nobody has. */
export function ConfidenceMeter({ level, className }: { level: Confidence; className?: string }) {
  const n = CONFIDENCE_LEVEL[level];
  return (
    <span className={cn("inline-flex items-center gap-2 text-[13px] font-medium text-foreground-strong", className)}>
      <span className="flex gap-0.5" aria-hidden="true">
        {[1, 2, 3].map((i) => (
          <span
            key={i}
            className={cn("h-3 w-1.5 rounded-[2px] transition-colors duration-300", i <= n ? "bg-primary" : "bg-border")}
          />
        ))}
      </span>
      {LEVEL_WORD[level]} confidence
    </span>
  );
}

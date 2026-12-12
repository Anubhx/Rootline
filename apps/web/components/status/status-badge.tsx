import { CircleAlert, CircleCheck, CircleHelp, type LucideIcon } from "lucide-react";
import type { CheckState } from "@/lib/health";

// Status is always an icon plus a word, never colour alone.
const CONFIG: Record<CheckState, { label: string; Icon: LucideIcon; className: string }> = {
  ok: { label: "Healthy", Icon: CircleCheck, className: "text-success-text" },
  failing: { label: "Failing", Icon: CircleAlert, className: "text-destructive" },
  unknown: { label: "Unknown", Icon: CircleHelp, className: "text-warning" },
};

export function StatusBadge({ state }: { state: CheckState }) {
  const { label, Icon, className } = CONFIG[state];
  return (
    <span className={`inline-flex items-center gap-1.5 text-[13px] font-medium ${className}`}>
      <Icon className="size-4" aria-hidden="true" />
      {label}
    </span>
  );
}

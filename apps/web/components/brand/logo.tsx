import { cn } from "@/lib/utils";

/** A root line with one branch: the product's idea in a mark that survives 16px. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 20 20" className={cn("size-5 text-primary", className)} fill="none" aria-hidden="true">
      <path d="M10 2.5v15" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
      <path d="M10 11.5c0-3 2.5-4.5 6-4.5" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
      <circle cx="10" cy="2.5" r="1.75" fill="currentColor" />
      <circle cx="16.25" cy="7" r="1.75" fill="currentColor" />
    </svg>
  );
}

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 text-base font-semibold tracking-tight text-foreground-strong", className)}>
      <LogoMark />
      Rootline
    </span>
  );
}

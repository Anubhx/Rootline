import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function PageContainer({ children, className, wide }: { children: ReactNode; className?: string; wide?: boolean }) {
  return <div className={cn("mx-auto w-full px-4 py-6 sm:px-6 lg:py-8", wide ? "max-w-[88rem]" : "max-w-6xl", className)}>{children}</div>;
}

export function PageHeader({
  kicker,
  title,
  description,
  actions,
}: {
  kicker?: ReactNode;
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 max-w-2xl">
        {kicker && <div className="mb-1.5 flex flex-wrap items-center gap-2 font-mono text-xs text-muted-foreground">{kicker}</div>}
        <h1 className="text-xl font-semibold tracking-tight text-foreground-strong sm:text-[22px]">{title}</h1>
        {description && <p className="mt-1.5 text-sm text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </header>
  );
}

export function SectionLabel({ children, className }: { children: ReactNode; className?: string }) {
  return <h2 className={cn("text-xs font-medium uppercase tracking-wider text-muted-foreground", className)}>{children}</h2>;
}

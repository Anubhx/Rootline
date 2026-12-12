"use client";

import { Activity, BookOpenText, Gauge, Inbox, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

type Item = { href: string; label: string; Icon: LucideIcon };

// Only routes that exist. Screens are added to this list as their phase lands.
export const NAV_ITEMS: Item[] = [
  { href: "/", label: "Incidents", Icon: Inbox },
  { href: "/evaluation", label: "Evaluation", Icon: Gauge },
  { href: "/about", label: "How it works", Icon: BookOpenText },
  { href: "/health", label: "Health", Icon: Activity },
];

export function Nav({ onNavigate, className }: { onNavigate?: () => void; className?: string }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Primary" className={cn("flex flex-col gap-0.5", className)}>
      {NAV_ITEMS.map(({ href, label, Icon }) => {
        const current = href === "/" ? pathname === "/" || pathname.startsWith("/incidents") : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={current ? "page" : undefined}
            className={cn(
              "flex h-8 items-center gap-2.5 rounded-md px-2.5 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground-strong",
              current && "bg-accent text-accent-foreground hover:bg-accent hover:text-accent-foreground",
            )}
          >
            <Icon className="size-4" aria-hidden="true" />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

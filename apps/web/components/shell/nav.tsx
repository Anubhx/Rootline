"use client";

import { Activity, Inbox, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

type Item = { href: string; label: string; Icon: LucideIcon };

// Only routes that exist. Screens are added to this list as their phase lands.
export const NAV_ITEMS: Item[] = [
  { href: "/", label: "Incidents", Icon: Inbox },
  { href: "/health", label: "Health", Icon: Activity },
];

export function Nav({ orientation }: { orientation: "vertical" | "horizontal" }) {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Primary"
      className={cn("flex gap-1", orientation === "vertical" ? "flex-col p-2" : "items-center")}
    >
      {NAV_ITEMS.map(({ href, label, Icon }) => {
        const current = href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={current ? "page" : undefined}
            className={cn(
              "flex h-8 items-center gap-2 rounded-md px-2 text-sm font-medium text-foreground hover:bg-muted",
              current && "bg-accent text-accent-foreground",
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

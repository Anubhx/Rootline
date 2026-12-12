import { FlaskConical } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Wordmark } from "@/components/brand/logo";
import { CommandMenu } from "@/components/shell/command-menu";
import { MobileNav } from "@/components/shell/mobile-nav";
import { Nav } from "@/components/shell/nav";
import { RoleSwitcher } from "@/components/shell/role-switcher";
import type { IndexEntry } from "@/lib/types";

/**
 * Sidebar 224px, top bar 48px (design system). Below 1024px the sidebar becomes a sheet
 * opened from the top bar, so every page stays keyboard and touch reachable.
 */
export function AppShell({ children, incidents = [] }: { children: ReactNode; incidents?: IndexEntry[] }) {
  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:border focus:bg-card focus:px-3 focus:py-1.5 focus:text-sm"
      >
        Skip to main content
      </a>
      <aside className="sticky top-0 hidden h-dvh w-56 shrink-0 flex-col border-r bg-card lg:flex">
        <div className="flex h-12 items-center border-b px-4">
          <Link href="/" aria-label="Rootline home">
            <Wordmark />
          </Link>
        </div>
        <Nav className="p-2" />
        <div className="mt-auto border-t p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-foreground-strong">
            <FlaskConical className="size-3.5 text-primary" aria-hidden="true" />
            Replay demo
          </p>
          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
            Recorded runs of the real pipeline on synthetic data. Nothing here touches a real system.
          </p>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-12 shrink-0 items-center gap-2 border-b bg-card px-3 sm:px-4">
          <MobileNav />
          <Link href="/" className="lg:hidden" aria-label="Rootline home">
            <Wordmark />
          </Link>
          <div className="ml-auto flex items-center gap-2">
            <CommandMenu incidents={incidents} />
            <RoleSwitcher />
          </div>
        </header>
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}

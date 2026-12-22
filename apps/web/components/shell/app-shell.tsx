import Link from "next/link";
import type { ReactNode } from "react";
import { Wordmark } from "@/components/brand/logo";
import { CommandMenu } from "@/components/shell/command-menu";
import { MobileNav } from "@/components/shell/mobile-nav";
import { Nav } from "@/components/shell/nav";
import { RoleSwitcher } from "@/components/shell/role-switcher";
import type { IndexEntry } from "@/lib/types";

/**
 * One 48px top bar holds the navigation, so pages get the full width. Below 1024px the links
 * move into a sheet. The replay notice is said once, at the foot of every page.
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
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-12 shrink-0 items-center gap-2 border-b bg-card px-3 sm:px-4">
          <MobileNav />
          <Link href="/" aria-label="Rootline home">
            <Wordmark />
          </Link>
          <Nav className="ml-6 hidden flex-row lg:flex" />
          <div className="ml-auto flex items-center gap-2">
            <CommandMenu incidents={incidents} />
            <RoleSwitcher />
          </div>
        </header>
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 outline-none">
          {children}
        </main>
        <footer className="border-t px-4 py-3 text-xs text-muted-foreground sm:px-6">
          Replay demo. Recorded runs of the pipeline on synthetic data. Nothing here touches a real system.
        </footer>
      </div>
    </div>
  );
}

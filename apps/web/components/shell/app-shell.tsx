import Link from "next/link";
import type { ReactNode } from "react";
import { Nav } from "@/components/shell/nav";

/**
 * Sidebar 224px, top bar 48px (design system). Below 1024px the sidebar becomes
 * a row of links in the top bar so every page stays keyboard reachable.
 */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:border focus:bg-card focus:px-3 focus:py-1.5 focus:text-sm"
      >
        Skip to main content
      </a>
      <aside className="hidden w-56 shrink-0 border-r bg-card lg:block">
        <div className="flex h-12 items-center border-b px-4">
          <Link href="/" className="text-base font-semibold text-foreground-strong">
            Rootline
          </Link>
        </div>
        <Nav orientation="vertical" />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 shrink-0 items-center gap-4 border-b bg-card px-4">
          <Link href="/" className="text-base font-semibold text-foreground-strong lg:hidden">
            Rootline
          </Link>
          <div className="lg:hidden">
            <Nav orientation="horizontal" />
          </div>
          <p className="ml-auto text-xs text-muted-foreground">Synthetic data only</p>
        </header>
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 p-6 outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}

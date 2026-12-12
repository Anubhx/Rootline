"use client";

import { useSyncExternalStore } from "react";

/** SSR-safe media query. The server snapshot is `false`, so the first paint is the mobile layout. */
export function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (notify) => {
      const m = window.matchMedia(query);
      m.addEventListener("change", notify);
      return () => m.removeEventListener("change", notify);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}

export const useIsDesktop = () => useMedia("(min-width: 1024px)");
export const usePrefersReducedMotion = () => useMedia("(prefers-reduced-motion: reduce)");

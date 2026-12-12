"use client";

import { useCallback, useEffect, useState } from "react";
import { usePrefersReducedMotion } from "@/hooks/use-media";

/**
 * Steps a recorded run forward one event at a time. With reduced motion the whole run is shown at
 * once. `shown` is how many events have played, so every display value derives from it.
 */
export function usePlayback(total: number, intervalMs = 120) {
  const reduced = usePrefersReducedMotion();
  const [shown, setShown] = useState(0);
  const [round, setRound] = useState(0);

  useEffect(() => {
    if (reduced) {
      const t = setTimeout(() => setShown(total), 0);
      return () => clearTimeout(t);
    }
    const reset = setTimeout(() => setShown(0), 0);
    const id = setInterval(() => setShown((s) => Math.min(total, s + 1)), intervalMs);
    return () => {
      clearTimeout(reset);
      clearInterval(id);
    };
  }, [reduced, total, intervalMs, round]);

  const skip = useCallback(() => setShown(total), [total]);
  const replay = useCallback(() => setRound((r) => r + 1), []);
  return { shown, done: shown >= total, skip, replay };
}

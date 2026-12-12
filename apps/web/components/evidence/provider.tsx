"use client";

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

type Rec = Record<string, unknown>;

interface Ctx {
  evidence: Record<string, Rec>;
  ordinal: (id: string) => number | null;
  openId: string | null;
  open: (id: string) => void;
  close: () => void;
}

const EvidenceContext = createContext<Ctx | null>(null);

export function EvidenceProvider({
  evidence,
  order,
  children,
}: {
  evidence: Record<string, Rec>;
  order: string[];
  children: ReactNode;
}) {
  const [openId, setOpenId] = useState<string | null>(null);
  const index = useMemo(() => new Map(order.map((id, i) => [id, i + 1])), [order]);
  const ordinal = useCallback((id: string) => index.get(id) ?? null, [index]);
  const value = useMemo<Ctx>(
    () => ({ evidence, ordinal, openId, open: setOpenId, close: () => setOpenId(null) }),
    [evidence, ordinal, openId],
  );
  return <EvidenceContext.Provider value={value}>{children}</EvidenceContext.Provider>;
}

export function useEvidence(): Ctx {
  const ctx = useContext(EvidenceContext);
  if (!ctx) throw new Error("useEvidence must be used inside EvidenceProvider");
  return ctx;
}

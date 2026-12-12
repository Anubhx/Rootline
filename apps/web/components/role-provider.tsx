"use client";

import { createContext, useCallback, useContext, useMemo, useSyncExternalStore, type ReactNode } from "react";

export type Role = "viewer" | "responder" | "approver";
export const ROLES: Role[] = ["viewer", "responder", "approver"];
export const ROLE_LABEL: Record<Role, string> = { viewer: "Viewer", responder: "Responder", approver: "Approver" };
export const ROLE_HELP: Record<Role, string> = {
  viewer: "Can read incidents and reports",
  responder: "Can start investigations",
  approver: "Can approve or reject actions",
};

const KEY = "rootline-role";
const listeners = new Set<() => void>();

function read(): Role {
  const v = typeof window === "undefined" ? null : window.localStorage.getItem(KEY);
  return ROLES.includes(v as Role) ? (v as Role) : "responder";
}

interface Ctx {
  role: Role;
  setRole: (r: Role) => void;
  can: (need: Role) => boolean;
}
const RoleContext = createContext<Ctx | null>(null);

/** A demo role switcher. It is not authentication: anyone can pick any role. */
export function RoleProvider({ children }: { children: ReactNode }) {
  const role = useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    read,
    () => "responder" as Role,
  );
  const setRole = useCallback((r: Role) => {
    window.localStorage.setItem(KEY, r);
    listeners.forEach((l) => l());
  }, []);
  const value = useMemo<Ctx>(
    () => ({ role, setRole, can: (need) => ROLES.indexOf(role) >= ROLES.indexOf(need) }),
    [role, setRole],
  );
  return <RoleContext.Provider value={value}>{children}</RoleContext.Provider>;
}

export function useRole(): Ctx {
  const ctx = useContext(RoleContext);
  if (!ctx) throw new Error("useRole must be used inside RoleProvider");
  return ctx;
}

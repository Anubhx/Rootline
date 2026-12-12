"use client";

import { ROLE_HELP, ROLE_LABEL, ROLES, useRole, type Role } from "@/components/role-provider";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export function RoleSwitcher() {
  const { role, setRole } = useRole();
  return (
    <div className="flex items-center gap-2">
      <span id="role-label" className="hidden text-xs text-muted-foreground sm:inline">
        Demo role
      </span>
      <Select value={role} onValueChange={(v) => setRole(v as Role)}>
        <SelectTrigger aria-labelledby="role-label" aria-label="Demo role" className="h-8 w-32 text-[13px]">
          <SelectValue>{(v: Role) => ROLE_LABEL[v]}</SelectValue>
        </SelectTrigger>
        <SelectContent align="end" className="w-64">
          {ROLES.map((r) => (
            <SelectItem key={r} value={r} className="items-start">
              <span className="flex flex-col">
                <span>{ROLE_LABEL[r]}</span>
                <span className="text-xs text-muted-foreground">{ROLE_HELP[r]}</span>
              </span>
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

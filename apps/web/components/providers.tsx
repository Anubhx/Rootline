"use client";

import { MotionConfig } from "motion/react";
import type { ReactNode } from "react";
import { RoleProvider } from "@/components/role-provider";
import { TooltipProvider } from "@/components/ui/tooltip";

export function Providers({ children }: { children: ReactNode }) {
  // reducedMotion="user" honours the OS setting for every motion component below.
  return (
    <MotionConfig reducedMotion="user">
      <TooltipProvider delay={200}>
        <RoleProvider>{children}</RoleProvider>
      </TooltipProvider>
    </MotionConfig>
  );
}

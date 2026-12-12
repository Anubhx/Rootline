"use client";

import { Play } from "lucide-react";
import Link from "next/link";
import { useRole } from "@/components/role-provider";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function StartButton({ slug, className }: { slug: string; className?: string }) {
  const { can, setRole } = useRole();
  if (can("responder")) {
    return (
      <Link href={`/incidents/${slug}/investigate`} className={cn(buttonVariants(), "gap-1.5", className)}>
        <Play className="size-3.5" aria-hidden="true" />
        Run investigation
      </Link>
    );
  }
  return (
    <div className="flex flex-col items-start gap-1.5 sm:items-end">
      <Button disabled className="gap-1.5">
        <Play className="size-3.5" aria-hidden="true" />
        Run investigation
      </Button>
      <p className="text-xs text-muted-foreground">
        Viewers can read, not start.{" "}
        <button type="button" onClick={() => setRole("responder")} className="rounded-sm text-primary underline underline-offset-2">
          Switch to responder
        </button>
      </p>
    </div>
  );
}

"use client";

import { Menu } from "lucide-react";
import { useState } from "react";
import { Wordmark } from "@/components/brand/logo";
import { Nav } from "@/components/shell/nav";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

export function MobileNav() {
  const [open, setOpen] = useState(false);
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger render={<Button variant="ghost" size="icon" aria-label="Open navigation" className="lg:hidden" />}>
        <Menu aria-hidden="true" />
      </SheetTrigger>
      <SheetContent side="left" className="w-72 gap-0">
        <SheetHeader className="border-b p-4">
          <SheetTitle>
            <Wordmark />
          </SheetTitle>
          <SheetDescription>Evidence-first incident investigation</SheetDescription>
        </SheetHeader>
        <Nav onNavigate={() => setOpen(false)} className="p-3" />
        <p className="mt-auto border-t p-4 text-xs leading-relaxed text-muted-foreground">
          <strong className="font-medium text-foreground-strong">Replay demo.</strong> Recorded runs of the real pipeline on
          synthetic data. Nothing here touches a real system.
        </p>
      </SheetContent>
    </Sheet>
  );
}

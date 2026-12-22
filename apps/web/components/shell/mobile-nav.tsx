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
      </SheetContent>
    </Sheet>
  );
}

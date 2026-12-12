"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { SeverityBadge } from "@/components/badges";
import { NAV_ITEMS } from "@/components/shell/nav";
import { Button } from "@/components/ui/button";
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandDialog } from "@/components/ui/command";
import type { IndexEntry } from "@/lib/types";

export function CommandMenu({ incidents }: { incidents: IndexEntry[] }) {
  const [open, setOpen] = useState(false);
  const router = useRouter();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const go = (href: string) => {
    setOpen(false);
    router.push(href);
  };

  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)} aria-label="Search incidents and pages" className="gap-2 px-2.5 text-muted-foreground">
        <Search className="size-4" aria-hidden="true" />
        <span className="hidden text-[13px] sm:inline">Search</span>
        <kbd className="hidden rounded-sm border bg-muted px-1 font-mono text-[11px] text-foreground sm:inline">⌘K</kbd>
      </Button>
      <CommandDialog open={open} onOpenChange={setOpen} title="Search" description="Jump to an incident or page">
        <Command>
          <CommandInput placeholder="Search incidents, services, pages" />
          <CommandList>
            <CommandEmpty>No match. Try a service name such as checkout.</CommandEmpty>
            <CommandGroup heading="Incidents">
              {incidents.map((i) => (
                <CommandItem key={i.slug} value={`${i.title} ${i.service} ${i.summary}`} onSelect={() => go(`/incidents/${i.slug}`)}>
                  <SeverityBadge severity={i.severity} />
                  <span className="truncate">{i.title}</span>
                  <span className="ml-auto font-mono text-xs text-muted-foreground">{i.service}</span>
                </CommandItem>
              ))}
            </CommandGroup>
            <CommandGroup heading="Pages">
              {NAV_ITEMS.map(({ href, label, Icon }) => (
                <CommandItem key={href} value={label} onSelect={() => go(href)}>
                  <Icon aria-hidden="true" />
                  {label}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>
      </CommandDialog>
    </>
  );
}

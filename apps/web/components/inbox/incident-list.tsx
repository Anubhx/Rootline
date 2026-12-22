"use client";

import { SearchX } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { ResultBadge, SeverityBadge } from "@/components/badges";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { clock } from "@/lib/format";
import type { IndexEntry } from "@/lib/types";

const SEV_ITEMS = [
  { value: "all", label: "All severities" },
  { value: "SEV1", label: "SEV1" },
  { value: "SEV2", label: "SEV2" },
];
const RESULT_ITEMS = [
  { value: "all", label: "Any result" },
  { value: "conclusive", label: "Cause found" },
  { value: "inconclusive", label: "Inconclusive" },
];

export type QueueEntry = IndexEntry & { lastChange: { label: string; when: string } | null };

function LastChange({ change }: { change: QueueEntry["lastChange"] }) {
  if (!change) return <span className="text-muted-foreground">No change in window</span>;
  return (
    <>
      <span className="font-mono text-xs text-foreground-strong">{change.label}</span>
      <span className="block text-xs text-muted-foreground">{change.when}</span>
    </>
  );
}

export function IncidentList({ entries }: { entries: QueueEntry[] }) {
  const [sev, setSev] = useState("all");
  const [result, setResult] = useState("all");
  const [q, setQ] = useState("");

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return entries.filter(
      (e) =>
        (sev === "all" || e.severity === sev) &&
        (result === "all" || e.result.status === result) &&
        (!needle || `${e.title} ${e.service} ${e.summary}`.toLowerCase().includes(needle)),
    );
  }, [entries, sev, result, q]);

  const filtered = sev !== "all" || result !== "all" || q !== "";

  return (
    <section aria-labelledby="inbox-heading">
      <h2 id="inbox-heading" className="sr-only">
        Incident list
      </h2>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input
          aria-label="Filter incidents"
          placeholder="Filter by title or service"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          className="h-8 w-full sm:w-64"
        />
        <Select value={sev} onValueChange={(v) => setSev(v ?? "all")} items={SEV_ITEMS}>
          <SelectTrigger aria-label="Severity" className="h-8 w-40 text-[13px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {SEV_ITEMS.map((i) => (
              <SelectItem key={i.value} value={i.value}>
                {i.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={result} onValueChange={(v) => setResult(v ?? "all")} items={RESULT_ITEMS}>
          <SelectTrigger aria-label="Investigation result" className="h-8 w-40 text-[13px]">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {RESULT_ITEMS.map((i) => (
              <SelectItem key={i.value} value={i.value}>
                {i.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <p className="ml-auto font-mono text-xs text-muted-foreground" aria-live="polite">
          {rows.length} of {entries.length}
        </p>
      </div>

      {rows.length === 0 ? (
        <div className="rounded-lg border bg-card p-8 text-center">
          <SearchX className="mx-auto size-5 text-muted-foreground" aria-hidden="true" />
          <h3 className="mt-2 text-base font-semibold text-foreground-strong">No incidents match</h3>
          <p className="mt-1 text-sm text-muted-foreground">Nothing fits those filters. Widen them to see all eight.</p>
          {filtered && (
            <Button
              variant="outline"
              className="mt-4"
              onClick={() => {
                setSev("all");
                setResult("all");
                setQ("");
              }}
            >
              Clear filters
            </Button>
          )}
        </div>
      ) : (
        <>
          {/* Desktop and tablet: a dense table with whole-row links. */}
          <div className="hidden overflow-hidden rounded-lg border bg-card md:block">
            <table className="w-full border-collapse text-[13px]">
              <thead>
                <tr className="h-9 border-b text-left text-xs text-muted-foreground">
                  <th scope="col" className="w-24 pl-4 font-medium">Severity</th>
                  <th scope="col" className="font-medium">Incident</th>
                  <th scope="col" className="w-52 font-medium">Last change before alert</th>
                  <th scope="col" className="w-60 pr-4 font-medium">Replay result</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((e) => (
                  <tr key={e.slug} className="group relative border-b align-top last:border-0 hover:bg-muted/50">
                    <td className="py-3 pl-4">
                      <SeverityBadge severity={e.severity} />
                    </td>
                    <td className="py-3 pr-4">
                      <Link
                        href={`/incidents/${e.slug}`}
                        className="block text-sm font-medium text-foreground-strong outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-ring"
                      >
                        {e.title}
                      </Link>
                      <span className="mt-0.5 block text-xs text-muted-foreground">{e.summary}</span>
                      <span className="mt-0.5 block font-mono text-xs text-muted-foreground">
                        {e.service} · {clock(e.started_at, false)} UTC
                      </span>
                    </td>
                    <td className="py-3 pr-4">
                      <LastChange change={e.lastChange} />
                    </td>
                    <td className="py-3 pr-4">
                      <ResultBadge status={e.result.status} category={e.result.category} />
                      <span className="mt-0.5 block pl-[22px] text-xs text-muted-foreground">{e.result.confidence} confidence</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Phones: one card per incident, thumb-sized targets. */}
          <ul className="grid gap-2 md:hidden">
            {rows.map((e) => (
              <li key={e.slug}>
                <Link
                  href={`/incidents/${e.slug}`}
                  className="block rounded-lg border bg-card p-3.5 outline-none transition-colors active:bg-muted focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <span className="flex items-center justify-between gap-2">
                    <SeverityBadge severity={e.severity} />
                    <span className="font-mono text-xs text-muted-foreground">
                      {e.service} · {clock(e.started_at, false)} UTC
                    </span>
                  </span>
                  <span className="mt-2 block text-[15px] font-medium leading-snug text-foreground-strong">{e.title}</span>
                  <span className="mt-0.5 block text-[13px] text-muted-foreground">{e.summary}</span>
                  <span className="mt-2 block text-xs text-muted-foreground">
                    {e.lastChange ? `Last change ${e.lastChange.label}, ${e.lastChange.when}` : "No change in window"}
                  </span>
                  <span className="mt-2.5 block border-t pt-2.5">
                    <ResultBadge status={e.result.status} category={e.result.category} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

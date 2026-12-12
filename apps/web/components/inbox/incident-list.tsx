"use client";

import { ArrowUpRight, SearchX } from "lucide-react";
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

export function IncidentList({ entries }: { entries: IndexEntry[] }) {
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
                <tr className="h-9 border-b bg-muted/60 text-left text-xs font-medium text-muted-foreground">
                  <th scope="col" className="w-24 pl-4 font-medium">Severity</th>
                  <th scope="col" className="font-medium">Incident</th>
                  <th scope="col" className="w-32 font-medium">Service</th>
                  <th scope="col" className="w-28 font-medium">Alert (UTC)</th>
                  <th scope="col" className="w-60 pr-4 font-medium">Replay result</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((e) => (
                  <tr key={e.slug} className="group relative h-[52px] border-b last:border-0 hover:bg-muted/50">
                    <td className="pl-4">
                      <SeverityBadge severity={e.severity} />
                    </td>
                    <td className="max-w-0 pr-4">
                      <Link
                        href={`/incidents/${e.slug}`}
                        className="block truncate font-medium text-foreground-strong outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-ring"
                      >
                        <span className="mr-2 font-mono text-xs font-normal text-muted-foreground">#{e.number}</span>
                        {e.title}
                      </Link>
                      <span className="block truncate text-xs text-muted-foreground">{e.summary}</span>
                    </td>
                    <td className="font-mono text-xs text-foreground">{e.service}</td>
                    <td className="font-mono text-xs tabular-nums text-foreground">{clock(e.started_at, false)}</td>
                    <td className="pr-4">
                      <span className="flex items-center justify-between gap-2">
                        <ResultBadge status={e.result.status} category={e.result.category} />
                        <ArrowUpRight className="size-4 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100" aria-hidden="true" />
                      </span>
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

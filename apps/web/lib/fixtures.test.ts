import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { citationOrderOf, onsetsOf, orderedSeries } from "@/lib/derive";
import { evidenceKind } from "@/lib/evidence";
import type { Fixture, IndexEntry } from "@/lib/types";

const dir = join(process.cwd(), "data", "replay");
const index: IndexEntry[] = JSON.parse(readFileSync(join(dir, "index.json"), "utf8"));
const load = (slug: string): Fixture => JSON.parse(readFileSync(join(dir, `${slug}.json`), "utf8"));

describe("replay fixtures as the UI consumes them", () => {
  it("lists all eight scenarios", () => {
    expect(index).toHaveLength(8);
  });

  it.each(index.map((i) => i.slug))("%s: every cited ID opens a record", (slug) => {
    const f = load(slug);
    const missing = citationOrderOf(f).filter((id) => !(id in f.evidence));
    expect(missing).toEqual([]);
  });

  it.each(index.map((i) => i.slug))("%s: the alerting metric leads the chart", (slug) => {
    const f = load(slug);
    const first = orderedSeries(f)[0];
    expect(first.service).toBe(f.incident.service);
  });

  it("scenario 8 is inconclusive, offers no interpretation and has a gap in its series", () => {
    const f = load("missing_telemetry");
    expect(f.investigation.report.status).toBe("inconclusive");
    expect(f.investigation.report.interpretation).toEqual([]);
    const primary = orderedSeries(f).find((s) => s.service === f.incident.service)!;
    const last = new Date(primary.points[primary.points.length - 1][0]).getTime();
    expect(last).toBeLessThan(new Date(f.incident.started_at).getTime() - 10 * 60_000);
  });

  it("scenario 7 sets the deploy aside and names the dependency", () => {
    const f = load("misleading_deploy");
    expect(f.investigation.decision.category).toBe("dependency_503");
    expect(f.investigation.ruled_out.map((r) => r.candidate)).toContain("dep:checkout:v2.15.1");
  });

  it("only write actions ask for approval", () => {
    for (const { slug } of index) {
      for (const a of load(slug).investigation.report.actions) expect(a.requires_approval).toBe(a.kind === "write");
    }
  });

  it("finds onsets from metric ids", () => {
    const o = onsetsOf(load("bad_deploy"));
    expect(o.length).toBeGreaterThan(0);
    expect(o[0].metric).toBeTruthy();
  });

  it("classifies evidence ids by kind", () => {
    expect(evidenceKind("dep:checkout:v2.14.0")).toBe("Deploy");
    expect(evidenceKind("met:checkout:error_rate:053")).toBe("Metric");
    expect(evidenceKind("log:checkout:00028")).toBe("Log");
    expect(evidenceKind("chunk:rb-checkout-rollback:0")).toBe("Runbook");
    expect(evidenceKind("alert:bad_deploy")).toBe("Alert");
    expect(evidenceKind("e52d888")).toBe("Commit");
  });
});

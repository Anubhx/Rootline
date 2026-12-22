import { describe, expect, it } from "vitest";
import bad from "@/data/replay/bad_deploy.json";
import blind from "@/data/replay/missing_telemetry.json";
import { handover, lastChangeBefore, offsetLabel, peakOfAlertMetric, plainTitle } from "@/lib/triage";
import type { Fixture } from "@/lib/types";

const f = bad as unknown as Fixture;
const inconclusive = blind as unknown as Fixture;
const alert = "2026-03-10T14:00:00Z";

describe("offsetLabel", () => {
  it("says how long before or after the alert", () => {
    expect(offsetLabel(alert, "2026-03-10T13:52:00Z")).toBe("8 min before");
    expect(offsetLabel(alert, alert)).toBe("at alert");
    expect(offsetLabel(alert, "2026-03-10T14:03:00Z")).toBe("3 min after");
  });
});

describe("lastChangeBefore", () => {
  it("picks the newest change at or before the alert", () => {
    expect(lastChangeBefore(f.changes, alert)?.version).toBe("v2.14.0");
  });
  it("ignores changes after the alert and returns null when there are none", () => {
    expect(lastChangeBefore(f.changes, "2026-03-10T13:00:00Z")).toBeNull();
    expect(lastChangeBefore([], alert)).toBeNull();
  });
});

describe("peakOfAlertMetric", () => {
  it("takes the highest value of the alerting metric", () => {
    expect(peakOfAlertMetric(f)).toBeCloseTo(0.18, 2);
  });
  it("is null, not zero, when there is no data", () => {
    expect(peakOfAlertMetric({ ...f, series: [] })).toBeNull();
  });
});

describe("plainTitle", () => {
  it("replaces metric codes with words", () => {
    expect(plainTitle("checkout latency_p95_ms leaves its baseline")).toBe("checkout p95 latency leaves its baseline");
  });
});

describe("handover", () => {
  it("states the cause, confidence, timeline and evidence IDs", () => {
    const text = handover(f, {});
    expect(text).toContain("SEV1");
    expect(text).toContain("Result: Bad deploy (high confidence)");
    expect(text).toContain("8 min before");
    for (const id of f.investigation.timeline[0].evidence_ids) expect(text).toContain(id);
    expect(text).toMatch(/waiting for approval/);
    expect(text).toContain("Synthetic data");
  });
  it("records a decision once one is made", () => {
    const i = f.investigation.report.actions.findIndex((a) => a.requires_approval);
    const text = handover(f, { [i]: { status: "approved", by: "approver", reason: "ok", at: alert } });
    expect(text).toContain("approved by approver");
    expect(text).not.toMatch(/waiting for approval/);
  });
  it("never names a cause when inconclusive", () => {
    const text = handover(inconclusive, {});
    expect(text).toContain("Result: Inconclusive");
    expect(text).not.toContain("Result: Bad deploy");
  });
});

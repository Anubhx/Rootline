import { describe, expect, it } from "vitest";
import { CATEGORY_LABEL, clock, dateTime, metricLabel, metricValue, minutesBetween } from "@/lib/format";

describe("format", () => {
  it("shows UTC clock times regardless of the machine's zone", () => {
    expect(clock("2026-03-10T13:52:07Z")).toBe("13:52:07");
    expect(clock("2026-03-10T13:52:07Z", false)).toBe("13:52");
    expect(dateTime("2026-03-10T14:00:00Z")).toBe("2026-03-10 14:00 UTC");
  });

  it("counts minutes between two instants", () => {
    expect(minutesBetween("2026-03-10T13:52:00Z", "2026-03-10T14:00:00Z")).toBe(8);
  });

  it("formats each metric the way a person would say it", () => {
    expect(metricValue("error_rate", 0.18)).toBe("18%");
    expect(metricValue("error_rate", 0.0044)).toBe("0.4%");
    expect(metricValue("latency_p95_ms", 260.4)).toBe("260 ms");
    expect(metricValue("latency_p95_ms", 2400)).toBe("2.4 s");
    expect(metricValue("queue_depth", 5400)).toBe("5,400");
    expect(metricLabel("db_pool_in_use")).toBe("DB connections in use");
    expect(metricLabel("unknown_metric")).toBe("unknown_metric");
  });

  it("has a label for every category the pipeline can produce", () => {
    for (const c of ["bad_deploy", "db_pool_exhaustion", "dependency_503", "memory_leak", "queue_backlog", "bad_timeout_config", "insufficient_evidence"]) {
      expect(CATEGORY_LABEL[c]).toBeTruthy();
    }
  });
});

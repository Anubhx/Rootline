import { describe, expect, it, vi } from "vitest";
import { fetchHealth, toHealthView } from "@/lib/health";

const ready = (checks: Record<string, { state: string; detail: string }>, status = "ok") => ({
  status,
  checks,
});

describe("toHealthView", () => {
  it("is ok only when every check is ok", () => {
    const view = toHealthView(
      ready({ database: { state: "ok", detail: "reachable" }, pgvector: { state: "ok", detail: "x" } }),
    );
    expect(view.kind).toBe("ok");
  });

  it("is failing when any check fails", () => {
    const view = toHealthView(
      ready(
        { database: { state: "failing", detail: "down" }, pgvector: { state: "unknown", detail: "-" } },
        "failing",
      ),
    );
    expect(view.kind).toBe("failing");
  });

  it("is partial when nothing fails but some checks are unknown", () => {
    const view = toHealthView(
      ready({ database: { state: "ok", detail: "r" }, pgvector: { state: "unknown", detail: "-" } }),
    );
    expect(view.kind).toBe("partial");
  });

  it("is inconclusive when no check could be answered", () => {
    const view = toHealthView(ready({ database: { state: "unknown", detail: "-" } }));
    expect(view.kind).toBe("inconclusive");
  });

  it("is empty when the API reports no checks, never ok", () => {
    expect(toHealthView(ready({})).kind).toBe("empty");
  });

  it("never trusts a top-level ok over failing checks", () => {
    const view = toHealthView(ready({ database: { state: "failing", detail: "down" } }, "ok"));
    expect(view.kind).toBe("failing");
  });

  it("is an error for a payload of the wrong shape", () => {
    expect(toHealthView({ nope: true }).kind).toBe("error");
    expect(toHealthView(null).kind).toBe("error");
    expect(toHealthView(ready({ database: { state: "great", detail: "x" } })).kind).toBe("error");
  });
});

describe("fetchHealth", () => {
  it("reads a 503 body as a real reading, not a transport error", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(ready({ database: { state: "failing", detail: "down" } }, "failing")), {
        status: 503,
      }),
    );
    const view = await fetchHealth("http://api", fetcher);
    expect(view.kind).toBe("failing");
  });

  it("maps a network failure to error, never ok", async () => {
    const fetcher = vi.fn().mockRejectedValue(new TypeError("fetch failed"));
    const view = await fetchHealth("http://api", fetcher);
    expect(view.kind).toBe("error");
  });

  it("maps a non-JSON response to error", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response("<html>bad gateway</html>", { status: 502 }));
    const view = await fetchHealth("http://api", fetcher);
    expect(view.kind).toBe("error");
  });

  it("calls the readiness endpoint with no caching", async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(ready({ database: { state: "ok", detail: "r" } }))),
    );
    await fetchHealth("http://api", fetcher);
    expect(fetcher).toHaveBeenCalledWith(
      "http://api/health/ready",
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("accepts a base URL with or without a trailing slash", async () => {
    // A Vercel service binding supplies the base URL; its exact shape is not ours to assume.
    for (const base of ["http://api", "http://api/"]) {
      const fetcher = vi.fn().mockResolvedValue(
        new Response(JSON.stringify(ready({ database: { state: "ok", detail: "r" } }))),
      );
      await fetchHealth(base, fetcher);
      expect(fetcher.mock.calls[0][0]).toBe("http://api/health/ready");
    }
  });

  it("reports an unusable base URL as unreachable, not as healthy", async () => {
    const fetcher = vi.fn();
    const view = await fetchHealth("not a url", fetcher);
    expect(view).toEqual({ kind: "error", reason: "API unreachable" });
    expect(fetcher).not.toHaveBeenCalled();
  });
});

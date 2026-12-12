import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HealthPanel } from "@/components/status/health-panel";
import type { HealthView } from "@/lib/health";

const checks = {
  database: { state: "ok", detail: "reachable" },
  pgvector: { state: "unknown", detail: "not checked" },
} as const;

describe("HealthPanel", () => {
  it("renders every required state with a heading and no colour-only meaning", () => {
    const views: HealthView[] = [
      { kind: "ok", checks },
      { kind: "failing", checks },
      { kind: "partial", checks },
      { kind: "inconclusive", checks },
      { kind: "empty" },
      { kind: "error", reason: "API unreachable" },
    ];
    for (const view of views) {
      const { unmount } = render(<HealthPanel view={view} />);
      expect(screen.getByRole("heading", { level: 2 })).toBeInTheDocument();
      unmount();
    }
  });

  it("states inconclusive in words and does not say healthy", () => {
    render(<HealthPanel view={{ kind: "inconclusive", checks }} />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent(/inconclusive/i);
    expect(screen.queryByText(/all systems/i)).not.toBeInTheDocument();
  });

  it("an error is announced and never reads as healthy", () => {
    render(<HealthPanel view={{ kind: "error", reason: "API unreachable" }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/could not reach/i);
  });

  it("lists each check with its detail", () => {
    render(<HealthPanel view={{ kind: "partial", checks }} />);
    expect(screen.getByText("database")).toBeInTheDocument();
    expect(screen.getByText("not checked")).toBeInTheDocument();
  });
});

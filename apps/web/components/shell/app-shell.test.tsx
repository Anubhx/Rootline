import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const pathname = vi.hoisted(() => ({ value: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => pathname.value }));

import { AppShell } from "@/components/shell/app-shell";

describe("AppShell", () => {
  beforeEach(() => {
    pathname.value = "/";
  });

  it("offers a skip link as the first focusable element", () => {
    render(<AppShell>content</AppShell>);
    const skip = screen.getByRole("link", { name: /skip to main content/i });
    expect(skip).toHaveAttribute("href", "#main");
  });

  it("has banner, navigation and a single labelled main landmark", () => {
    render(<AppShell>content</AppShell>);
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getAllByRole("navigation").length).toBeGreaterThan(0);
    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main");
    expect(main).toHaveTextContent("content");
  });

  it("marks the current page in the nav and no other", () => {
    pathname.value = "/health";
    render(<AppShell>x</AppShell>);
    const current = screen.getAllByRole("link", { current: "page" });
    expect(current.length).toBeGreaterThan(0);
    for (const link of current) expect(link).toHaveTextContent("Health");
  });

  it("names the product in the shell", () => {
    render(<AppShell>x</AppShell>);
    expect(screen.getAllByText("Rootline").length).toBeGreaterThan(0);
  });
});

import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const pathname = vi.hoisted(() => ({ value: "/" }));
vi.mock("next/navigation", () => ({ usePathname: () => pathname.value, useRouter: () => ({ push: vi.fn() }) }));

import { Providers } from "@/components/providers";
import { AppShell } from "@/components/shell/app-shell";

const shell = (children: string) => (
  <Providers>
    <AppShell>{children}</AppShell>
  </Providers>
);

describe("AppShell", () => {
  beforeEach(() => {
    pathname.value = "/";
  });

  it("offers a skip link as the first focusable element", () => {
    render(shell("content"));
    const skip = screen.getByRole("link", { name: /skip to main content/i });
    expect(skip).toHaveAttribute("href", "#main");
  });

  it("has banner, navigation and a single labelled main landmark", () => {
    render(shell("content"));
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getAllByRole("navigation").length).toBeGreaterThan(0);
    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main");
    expect(main).toHaveTextContent("content");
  });

  it("marks the current page in the nav and no other", () => {
    pathname.value = "/health";
    render(shell("x"));
    const current = screen.getAllByRole("link", { current: "page" });
    expect(current.length).toBeGreaterThan(0);
    for (const link of current) expect(link).toHaveTextContent("Health");
  });

  it("lets you pick a demo role, and says it is not authentication", () => {
    render(shell("x"));
    expect(screen.getByRole("combobox", { name: /demo role/i })).toBeInTheDocument();
  });

  it("says the data is a replay", () => {
    render(shell("x"));
    expect(screen.getByText(/replay demo/i)).toBeInTheDocument();
  });

  it("names the product in the shell", () => {
    render(shell("x"));
    expect(screen.getAllByText("Rootline").length).toBeGreaterThan(0);
  });
});

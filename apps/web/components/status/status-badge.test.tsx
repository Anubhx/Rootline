import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusBadge } from "@/components/status/status-badge";

describe("StatusBadge", () => {
  it.each([
    ["ok", "Healthy"],
    ["failing", "Failing"],
    ["unknown", "Unknown"],
  ] as const)("shows an icon and the word for %s", (state, word) => {
    const { container } = render(<StatusBadge state={state} />);
    expect(screen.getByText(word)).toBeInTheDocument();
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("hides the icon from assistive tech since the word carries the meaning", () => {
    const { container } = render(<StatusBadge state="ok" />);
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });
});

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ActionCard } from "@/components/investigation/approval";
import { EvidenceProvider } from "@/components/evidence/provider";
import { Providers } from "@/components/providers";
import type { ReportAction } from "@/lib/types";

const action: ReportAction = {
  title: "Roll back checkout",
  kind: "write",
  requires_approval: true,
  risk: "Brief capacity dip.",
  rollback_path: "Redeploy once fixed.",
  evidence_ids: ["dep:checkout:v2.14.0"],
};

function setup(role: string, onDecide = vi.fn(), decision?: Parameters<typeof ActionCard>[0]["decision"]) {
  window.localStorage.setItem("rootline-role", role);
  render(
    <Providers>
      <EvidenceProvider evidence={{}} order={["dep:checkout:v2.14.0"]}>
        <ul>
          <ActionCard action={action} decision={decision} onDecide={onDecide} />
        </ul>
      </EvidenceProvider>
    </Providers>,
  );
  return onDecide;
}

describe("ActionCard approval gating", () => {
  beforeEach(() => window.localStorage.clear());

  it("gives a viewer no way to approve", () => {
    setup("viewer");
    expect(screen.queryByRole("button", { name: /^approve/i })).not.toBeInTheDocument();
    expect(screen.getByText(/waiting for an approver/i)).toBeInTheDocument();
  });

  it("gives a responder no way to approve either", () => {
    setup("responder");
    expect(screen.queryByRole("button", { name: /^approve/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /switch to approver/i })).toBeInTheDocument();
  });

  it("lets an approver decide only after writing a reason", async () => {
    const onDecide = setup("approver");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /^approve/i }));
    const confirm = screen.getByRole("button", { name: /approve and run/i });
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText(/reason/i), "short");
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText(/reason/i), " but long enough now");
    expect(confirm).toBeEnabled();
    await user.click(confirm);
    expect(onDecide).toHaveBeenCalledTimes(1);
    expect(onDecide.mock.calls[0][0]).toMatchObject({ status: "approved", by: "approver" });
  });

  it("records a rejection as a rejection", async () => {
    const onDecide = setup("approver");
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /^reject/i }));
    await user.type(screen.getByLabelText(/reason/i), "Not safe during the sale");
    await user.click(screen.getByRole("button", { name: /^reject$/i }));
    expect(onDecide.mock.calls[0][0]).toMatchObject({ status: "rejected" });
  });

  it("says plainly that an approved action changed nothing real", () => {
    setup("approver", vi.fn(), { status: "approved", by: "approver", reason: "Looks right", at: "2026-03-10T14:05:00Z" });
    expect(screen.getByText(/nothing in a real system was changed/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^approve/i })).not.toBeInTheDocument();
  });

  it("does not ask for approval on a read-only action", () => {
    window.localStorage.setItem("rootline-role", "approver");
    render(
      <Providers>
        <EvidenceProvider evidence={{}} order={[]}>
          <ul>
            <ActionCard action={{ ...action, kind: "read", requires_approval: false }} decision={undefined} onDecide={vi.fn()} />
          </ul>
        </EvidenceProvider>
      </Providers>,
    );
    expect(screen.queryByRole("button", { name: /^approve/i })).not.toBeInTheDocument();
    expect(screen.getByText(/runs without approval/i)).toBeInTheDocument();
  });
});

"use client";

import { Ban, CircleCheck, Eye, Lock, PencilLine, Undo2 } from "lucide-react";
import { useState } from "react";
import { Citations } from "@/components/evidence/chip";
import { useRole, type Role } from "@/components/role-provider";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { clock } from "@/lib/format";
import type { ReportAction } from "@/lib/types";

export interface Decision {
  status: "approved" | "rejected";
  by: Role;
  reason: string;
  at: string;
}

const MIN_REASON = 8;

export function ActionCard({
  action,
  decision,
  onDecide,
}: {
  action: ReportAction;
  decision: Decision | undefined;
  onDecide: (d: Decision) => void;
}) {
  const { role, setRole, can } = useRole();
  const [pending, setPending] = useState<"approved" | "rejected" | null>(null);
  const [reason, setReason] = useState("");
  const write = action.kind === "write";
  const valid = reason.trim().length >= MIN_REASON;

  const confirm = () => {
    if (!pending || !valid) return;
    onDecide({ status: pending, by: role, reason: reason.trim(), at: new Date().toISOString() });
    setPending(null);
    setReason("");
  };

  return (
    <li className="rounded-lg border bg-card">
      <div className="p-3.5">
        <div className="flex items-start gap-2">
          {write ? (
            <PencilLine className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
          ) : (
            <Eye className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          )}
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium leading-snug text-foreground-strong">{action.title}</p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {write ? "Changes a system. Needs an approver." : "Read-only. Runs without approval."}
            </p>
          </div>
        </div>
        {write && (
          <dl className="mt-3 space-y-2 text-[13px]">
            <div>
              <dt className="text-xs font-medium text-muted-foreground">Risk</dt>
              <dd className="text-foreground">{action.risk}</dd>
            </div>
            <div>
              <dt className="flex items-center gap-1 text-xs font-medium text-muted-foreground">
                <Undo2 className="size-3" aria-hidden="true" />
                Rollback
              </dt>
              <dd className="text-foreground">{action.rollback_path}</dd>
            </div>
          </dl>
        )}
        <div className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
          Because of <Citations ids={action.evidence_ids} />
        </div>
      </div>

      {write && (
        <div className="border-t bg-background px-3.5 py-3">
          {decision ? (
            <div className="flex items-start gap-2 text-[13px]" role="status">
              {decision.status === "approved" ? (
                <CircleCheck className="mt-0.5 size-4 shrink-0 text-success-text" aria-hidden="true" />
              ) : (
                <Ban className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden="true" />
              )}
              <div>
                <p className="font-medium text-foreground-strong">
                  {decision.status === "approved" ? "Approved" : "Rejected"} by {decision.by} at {clock(decision.at)} UTC
                </p>
                <p className="text-foreground">&ldquo;{decision.reason}&rdquo;</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {decision.status === "approved"
                    ? "Run through the simulator. Nothing in a real system was changed."
                    : "Nothing was run. The rejection is on the audit trail."}
                </p>
              </div>
            </div>
          ) : can("approver") ? (
            <div className="flex flex-wrap items-center gap-2">
              <Button onClick={() => setPending("approved")}>Approve…</Button>
              <Button variant="outline" onClick={() => setPending("rejected")}>
                Reject…
              </Button>
              <span className="text-xs text-muted-foreground">A reason is required either way.</span>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
              <span className="flex items-center gap-1.5 text-[13px] text-foreground">
                <Lock className="size-4 text-muted-foreground" aria-hidden="true" />
                Waiting for an approver. You are a {role}.
              </span>
              <button
                type="button"
                onClick={() => setRole("approver")}
                className="rounded-sm text-[13px] text-primary underline underline-offset-2"
              >
                Switch to approver
              </button>
            </div>
          )}
        </div>
      )}

      <AlertDialog open={pending !== null} onOpenChange={(o) => !o && setPending(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{pending === "approved" ? "Approve this action?" : "Reject this action?"}</AlertDialogTitle>
            <AlertDialogDescription>
              {pending === "approved"
                ? `You are approving “${action.title}”. In this demo it runs through a simulator and changes nothing real.`
                : `You are rejecting “${action.title}”. Nothing will run.`}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <div className="space-y-1.5">
            <label htmlFor="reason" className="text-[13px] font-medium text-foreground-strong">
              Reason
            </label>
            <Textarea
              id="reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Why is this the right call?"
              rows={3}
              maxLength={1000}
              aria-describedby="reason-help"
            />
            <p id="reason-help" className="text-xs text-muted-foreground">
              At least {MIN_REASON} characters. This is written to the audit trail with your role ({role}).
            </p>
          </div>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <Button onClick={confirm} disabled={!valid} variant={pending === "rejected" ? "outline" : "default"}>
              {pending === "approved" ? "Approve and run" : "Reject"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </li>
  );
}

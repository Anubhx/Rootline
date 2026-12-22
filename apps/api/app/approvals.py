"""Approvals and audit. The only place in the codebase allowed to perform an action.

Rules this module enforces (CLAUDE.md hard rule 4):
  - a write action exists first as a *proposal*, with an approval row in state 'pending'
  - only the 'approver' role can decide, and must give a reason
  - an action runs only if its approval is 'approved', and runs exactly once
  - every step is written to the audit log with who did it
A test walks the source tree and fails if anything else calls `.perform(`.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

import psycopg
from psycopg.rows import dict_row

from app.redact import redact, redact_value

ROLES = ("viewer", "responder", "approver")


class ApprovalError(Exception):
    pass


class PermissionDenied(ApprovalError):
    pass


class NotApproved(ApprovalError):
    pass


class AlreadyDecided(ApprovalError):
    pass


class AlreadyExecuted(ApprovalError):
    pass


class ApprovalNotFound(ApprovalError):
    pass


class Adapter(Protocol):
    def perform(self, proposal: dict[str, Any]) -> dict[str, Any]: ...


class SimulatedAdapter:
    """Stands in for GitHub, Jira, Slack and the deploy system. It changes nothing real."""

    def perform(self, proposal: dict[str, Any]) -> dict[str, Any]:
        return {"simulated": True, "performed": proposal["title"], "note": "No real system was changed."}


class PgApprovals:
    def __init__(self, conn: psycopg.Connection, adapter: Adapter) -> None:
        self.conn = conn
        self._adapter = adapter

    # ---- audit ------------------------------------------------------------------------
    def log(self, run_id: str | None, actor: str, event_type: str, detail: dict[str, Any]) -> None:
        self.conn.execute(
            "INSERT INTO audit_events (investigation_id, actor, event_type, detail) VALUES (%s,%s,%s,%s)",
            (run_id, actor, event_type, json.dumps(redact_value(detail))),
        )

    def audit(self, run_id: str) -> list[dict[str, Any]]:
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SELECT event_type, actor, detail, ts FROM audit_events WHERE investigation_id=%s ORDER BY id",
                (run_id,),
            )
            return cur.fetchall()

    # ---- lifecycle --------------------------------------------------------------------
    def create(self, run_id: str, actions: list[dict[str, Any]]) -> list[str]:
        """Idempotent: a resumed graph re-runs its node and must not duplicate proposals."""
        ids = []
        for i, action in enumerate(actions):
            if action.get("kind") != "write" or not action.get("requires_approval"):
                raise ValueError("only write actions that require approval are proposed")
            aid = f"apr-{run_id}-{i}"
            ids.append(aid)
            row = self.conn.execute(
                "INSERT INTO approvals (id, investigation_id, proposal) VALUES (%s,%s,%s)"
                " ON CONFLICT (id) DO NOTHING RETURNING id",
                (aid, run_id, json.dumps(redact_value(action))),
            ).fetchone()
            if row:
                self.log(run_id, "investigator", "action_proposed", {"approval_id": aid, "title": action["title"]})
        return ids

    def get(self, approval_id: str) -> dict[str, Any]:
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM approvals WHERE id=%s", (approval_id,))
            row = cur.fetchone()
        if not row:
            raise ApprovalNotFound(approval_id)
        return row

    def for_run(self, run_id: str) -> list[dict[str, Any]]:
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM approvals WHERE investigation_id=%s ORDER BY id", (run_id,))
            return cur.fetchall()

    def decide(self, approval_id: str, decision: str, *, actor: str, role: str, reason: str) -> dict[str, Any]:
        if role != "approver":
            raise PermissionDenied(f"role {role!r} cannot decide approvals")
        if decision not in ("approved", "rejected"):
            raise ValueError("decision must be 'approved' or 'rejected'")
        if not reason.strip():
            raise ValueError("a reason is required")
        # One transaction: a decision must never be stored without its audit record.
        with self.conn.transaction():
            row = self.conn.execute(
                "UPDATE approvals SET decision=%s, actor=%s, role=%s, reason=%s, decided_at=now()"
                " WHERE id=%s AND decision='pending' RETURNING investigation_id",
                (decision, actor, role, redact(reason.strip()), approval_id),
            ).fetchone()
            if not row:
                self.get(approval_id)  # raises ApprovalNotFound if it does not exist
                raise AlreadyDecided(approval_id)
            self.log(
                row[0],
                actor,
                "approval_decided",
                {"approval_id": approval_id, "decision": decision, "role": role, "reason": reason.strip()},
            )
        return self.get(approval_id)

    def execute(self, approval_id: str) -> dict[str, Any]:
        with self.conn.transaction():
            with self.conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SELECT * FROM approvals WHERE id=%s FOR UPDATE", (approval_id,))
                row = cur.fetchone()
            if not row:
                raise ApprovalNotFound(approval_id)
            if row["executed_at"] is not None:
                raise AlreadyExecuted(approval_id)
            if row["decision"] != "approved":
                raise NotApproved(f"{approval_id} is {row['decision']}, not approved")
            result = self._adapter.perform(row["proposal"])
            self.conn.execute(
                "UPDATE approvals SET executed_at=now(), execution=%s WHERE id=%s",
                (json.dumps(result), approval_id),
            )
            self.log(
                row["investigation_id"], "system", "action_executed", {"approval_id": approval_id, "result": result}
            )
        return result

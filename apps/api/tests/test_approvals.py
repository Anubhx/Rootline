from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from app.approvals import (
    AlreadyDecided,
    AlreadyExecuted,
    NotApproved,
    PermissionDenied,
    PgApprovals,
    SimulatedAdapter,
)

ACTION = {
    "title": "Roll back checkout",
    "kind": "write",
    "risk": "brief dip",
    "rollback_path": "redeploy",
    "evidence_ids": ["dep:checkout:v2.14.0"],
    "requires_approval": True,
}


@pytest.fixture
def ap(conn):
    conn.execute("DELETE FROM investigations WHERE id LIKE 'apt-%'")
    conn.execute(
        "INSERT INTO investigations (id, incident_id, thread_id, status) VALUES ('apt-1','inc:bad_deploy','apt-1','running')"
    )
    yield PgApprovals(conn, SimulatedAdapter())
    conn.execute("DELETE FROM investigations WHERE id LIKE 'apt-%'")
    conn.execute("DELETE FROM audit_events WHERE investigation_id LIKE 'apt-%'")


def test_creating_proposals_is_idempotent_and_audited(ap, conn) -> None:
    ids = ap.create("apt-1", [ACTION])
    assert ap.create("apt-1", [ACTION]) == ids  # a resumed graph re-runs the node
    assert conn.execute("SELECT count(*) FROM approvals WHERE investigation_id='apt-1'").fetchone()[0] == 1
    assert ap.get(ids[0])["decision"] == "pending"
    events = [e["event_type"] for e in ap.audit("apt-1")]
    assert events.count("action_proposed") == 1


def test_an_action_cannot_run_before_a_decision(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    with pytest.raises(NotApproved):
        ap.execute(aid)
    assert ap.get(aid)["executed_at"] is None


def test_a_rejected_action_never_runs(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    ap.decide(aid, "rejected", actor="sam", role="approver", reason="Not confident in the cause")
    with pytest.raises(NotApproved):
        ap.execute(aid)


def test_an_approved_action_runs_exactly_once(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    ap.decide(aid, "approved", actor="sam", role="approver", reason="Evidence matches the deploy")
    out = ap.execute(aid)
    assert out["simulated"] is True
    with pytest.raises(AlreadyExecuted):
        ap.execute(aid)
    row = ap.get(aid)
    assert row["actor"] == "sam" and row["reason"] and row["executed_at"] is not None


@pytest.mark.parametrize("role", ["viewer", "responder", "nobody"])
def test_only_an_approver_can_decide(ap, role: str) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    with pytest.raises(PermissionDenied):
        ap.decide(aid, "approved", actor="x", role=role, reason="because")
    assert ap.get(aid)["decision"] == "pending"


def test_a_decision_needs_a_reason(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    with pytest.raises(ValueError):
        ap.decide(aid, "approved", actor="sam", role="approver", reason="   ")


def test_a_decision_cannot_be_changed(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    ap.decide(aid, "rejected", actor="sam", role="approver", reason="no")
    with pytest.raises(AlreadyDecided):
        ap.decide(aid, "approved", actor="sam", role="approver", reason="changed my mind")


def test_the_audit_trail_records_who_decided_and_what_ran(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    ap.decide(aid, "approved", actor="sam", role="approver", reason="matches")
    ap.execute(aid)
    trail = ap.audit("apt-1")
    assert [e["event_type"] for e in trail] == ["action_proposed", "approval_decided", "action_executed"]
    assert trail[1]["actor"] == "sam" and trail[1]["detail"]["decision"] == "approved"


def test_a_write_action_without_the_approval_flag_is_refused(ap) -> None:
    with pytest.raises(ValueError):
        ap.create("apt-1", [{**ACTION, "kind": "read", "requires_approval": False}])


def test_nothing_outside_the_approvals_module_can_perform_an_action() -> None:
    """Structural guard: `.perform(` may only be called from app/approvals.py."""
    root = Path(__file__).resolve().parent.parent / "app"
    offenders = []
    for path in root.rglob("*.py"):
        if path.name == "approvals.py":
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "perform":
                offenders.append(f"{path.name}:{node.lineno}")
    assert offenders == []


def test_audit_detail_is_json_and_holds_no_secrets(ap) -> None:
    (aid,) = ap.create("apt-1", [{**ACTION, "title": "Use api_key=sk_live_ABCDEF123456 to roll back"}])
    blob = json.dumps(ap.audit("apt-1"), default=str)
    assert "ABCDEF123456" not in blob


def test_a_secret_at_the_end_of_a_reason_is_redacted_and_still_audited(ap) -> None:
    (aid,) = ap.create("apt-1", [ACTION])
    ap.decide(aid, "approved", actor="sam", role="approver", reason="Rotate it, password=hunter2")
    decided = [e for e in ap.audit("apt-1") if e["event_type"] == "approval_decided"]
    assert decided[0]["detail"]["reason"] == "Rotate it, password=[REDACTED]"

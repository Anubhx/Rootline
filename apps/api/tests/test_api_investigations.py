from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.db import DbStatus
from app.main import create_app
from app.rag.index import ingest

RESPONDER = {"X-Rootline-Role": "responder", "X-Rootline-Actor": "priya"}
APPROVER = {"X-Rootline-Role": "approver", "X-Rootline-Actor": "sam"}
VIEWER = {"X-Rootline-Role": "viewer", "X-Rootline-Actor": "guest"}


@pytest.fixture
def client(conn):
    ingest(conn)
    return TestClient(create_app(db_check=lambda: DbStatus(True, True)))


def start(client, slug="bad_deploy", headers=RESPONDER) -> str:
    res = client.post(f"/api/incidents/inc:{slug}/investigations", headers=headers)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_incident_list_comes_from_the_seeded_database(client) -> None:
    rows = client.get("/api/incidents").json()
    assert {"inc:bad_deploy", "inc:missing_telemetry"} <= {r["id"] for r in rows}
    r = next(r for r in rows if r["id"] == "inc:bad_deploy")
    assert r["severity"] == "SEV1" and r["service"] == "checkout"


def test_a_viewer_can_read_but_not_start_an_investigation(client) -> None:
    assert client.get("/api/incidents", headers=VIEWER).status_code == 200
    assert client.post("/api/incidents/inc:bad_deploy/investigations", headers=VIEWER).status_code == 403
    assert client.post("/api/incidents/inc:bad_deploy/investigations").status_code == 403  # no header: viewer
    bad = client.post("/api/incidents/inc:bad_deploy/investigations", headers={"X-Rootline-Role": "root"})
    assert bad.status_code == 400


def test_an_investigation_with_a_write_action_waits_for_approval(client) -> None:
    run_id = start(client)
    body = client.get(f"/api/investigations/{run_id}").json()
    assert body["status"] == "awaiting_approval"
    assert body["report"]["status"] == "conclusive" and body["report"]["category"] == "bad_deploy"
    assert body["mode"] == "offline" and body["llm"]["calls_used"] == 0
    assert "records" not in body, "raw records are served one at a time"
    rows = body["approval_rows"]
    assert rows and rows[0]["decision"] == "pending" and rows[0]["executed"] is False
    assert rows[0]["risk"] and rows[0]["rollback_path"] and rows[0]["evidence_ids"]
    assert any(p["document_id"] == "rb-checkout-rollback" for p in body["passages"])


def test_only_an_approver_can_decide_and_approval_runs_the_action_once(client) -> None:
    run_id = start(client)
    aid = client.get(f"/api/investigations/{run_id}").json()["approval_rows"][0]["id"]
    body = {"decision": "approved", "reason": "Evidence matches the deploy"}
    assert client.post(f"/api/approvals/{aid}/decision", json=body, headers=RESPONDER).status_code == 403
    assert client.post(f"/api/approvals/{aid}/decision", json=body, headers=VIEWER).status_code == 403
    assert client.get(f"/api/investigations/{run_id}").json()["approval_rows"][0]["executed"] is False

    ok = client.post(f"/api/approvals/{aid}/decision", json=body, headers=APPROVER)
    assert ok.status_code == 200 and ok.json()["run_status"] == "complete"
    run = client.get(f"/api/investigations/{run_id}").json()
    assert run["status"] == "complete" and run["approval_rows"][0]["executed"] is True
    assert run["approvals"][0]["outcome"]["simulated"] is True

    again = client.post(f"/api/approvals/{aid}/decision", json=body, headers=APPROVER)
    assert again.status_code == 409


def test_rejecting_runs_nothing_and_a_reason_is_required(client) -> None:
    run_id = start(client)
    aid = client.get(f"/api/investigations/{run_id}").json()["approval_rows"][0]["id"]
    blank = client.post(
        f"/api/approvals/{aid}/decision", json={"decision": "rejected", "reason": " "}, headers=APPROVER
    )
    assert blank.status_code == 422
    ok = client.post(
        f"/api/approvals/{aid}/decision", json={"decision": "rejected", "reason": "Not confident"}, headers=APPROVER
    )
    assert ok.status_code == 200
    run = client.get(f"/api/investigations/{run_id}").json()
    assert run["approval_rows"][0]["executed"] is False and run["approvals"][0]["executed"] is False


def test_the_audit_trail_names_who_did_what(client) -> None:
    run_id = start(client)
    aid = client.get(f"/api/investigations/{run_id}").json()["approval_rows"][0]["id"]
    client.post(f"/api/approvals/{aid}/decision", json={"decision": "approved", "reason": "ok"}, headers=APPROVER)
    trail = client.get(f"/api/investigations/{run_id}/audit").json()
    kinds = [e["event_type"] for e in trail]
    assert kinds[0] == "investigation_started" and trail[0]["actor"] == "priya"
    assert "tool_call" in kinds and kinds.index("action_proposed") < kinds.index("approval_decided") < kinds.index(
        "action_executed"
    )
    decided = next(e for e in trail if e["event_type"] == "approval_decided")
    assert decided["actor"] == "sam" and decided["detail"]["decision"] == "approved"


def test_missing_telemetry_comes_back_inconclusive_with_nothing_to_approve(client) -> None:
    run_id = start(client, "missing_telemetry")
    body = client.get(f"/api/investigations/{run_id}").json()
    assert body["status"] == "complete" and body["approval_rows"] == []
    assert body["report"]["status"] == "inconclusive" and body["report"]["interpretation"] == []


def test_events_stream_as_server_sent_events(client) -> None:
    run_id = start(client)
    res = client.get(f"/api/investigations/{run_id}/events")
    assert res.headers["content-type"].startswith("text/event-stream")
    assert "event: node_started" in res.text and "event: report_ready" in res.text
    assert "event: approval_requested" in res.text


def test_every_cited_id_opens_its_raw_record(client) -> None:
    run_id = start(client)
    body = client.get(f"/api/investigations/{run_id}").json()
    cited = {i for c in [*body["report"]["facts"], *body["report"]["interpretation"]] for i in c["evidence_ids"]}
    assert cited
    for eid in cited:
        res = client.get(f"/api/investigations/{run_id}/evidence/{eid}")
        assert res.status_code == 200 and res.json()["id"] == eid and res.json()["record"]


def test_unknown_things_are_404_and_do_not_leak_internals(client) -> None:
    assert client.post("/api/incidents/inc:nope/investigations", headers=RESPONDER).status_code == 404
    assert client.get("/api/investigations/inv-nope").status_code == 404
    assert (
        client.post(
            "/api/approvals/apr-nope/decision", json={"decision": "approved", "reason": "x"}, headers=APPROVER
        ).status_code
        == 404
    )
    run_id = start(client)
    res = client.get(f"/api/investigations/{run_id}/evidence/log:ghost:1")
    assert res.status_code == 404 and "Traceback" not in res.text

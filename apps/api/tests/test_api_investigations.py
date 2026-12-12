from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.db import DbStatus
from app.main import create_app


@pytest.fixture
def client(conn):
    return TestClient(create_app(db_check=lambda: DbStatus(True, True)))


def test_incident_list_comes_from_the_seeded_database(client) -> None:
    rows = client.get("/api/incidents").json()
    ids = {r["id"] for r in rows}
    assert {"inc:bad_deploy", "inc:missing_telemetry"} <= ids
    r = next(r for r in rows if r["id"] == "inc:bad_deploy")
    assert r["severity"] == "SEV1" and r["service"] == "checkout"


def test_an_investigation_runs_and_can_be_read_back(client) -> None:
    res = client.post("/api/incidents/inc:bad_deploy/investigations")
    assert res.status_code == 201
    run_id = res.json()["id"]
    body = client.get(f"/api/investigations/{run_id}").json()
    assert body["report"]["status"] == "conclusive" and body["report"]["category"] == "bad_deploy"
    assert body["mode"] == "offline" and body["llm"]["calls_used"] == 0
    assert "records" not in body, "raw records are served one at a time"


def test_missing_telemetry_comes_back_inconclusive_over_the_api(client) -> None:
    run_id = client.post("/api/incidents/inc:missing_telemetry/investigations").json()["id"]
    body = client.get(f"/api/investigations/{run_id}").json()
    assert body["report"]["status"] == "inconclusive"
    assert body["report"]["interpretation"] == []


def test_events_stream_as_server_sent_events(client) -> None:
    run_id = client.post("/api/incidents/inc:bad_deploy/investigations").json()["id"]
    res = client.get(f"/api/investigations/{run_id}/events")
    assert res.headers["content-type"].startswith("text/event-stream")
    assert "event: node_started" in res.text and "event: report_ready" in res.text


def test_every_cited_id_opens_its_raw_record(client) -> None:
    run_id = client.post("/api/incidents/inc:bad_deploy/investigations").json()["id"]
    body = client.get(f"/api/investigations/{run_id}").json()
    cited = {i for c in body["report"]["interpretation"] for i in c["evidence_ids"]}
    assert cited
    for eid in cited:
        res = client.get(f"/api/investigations/{run_id}/evidence/{eid}")
        assert res.status_code == 200 and res.json()["id"] == eid and res.json()["record"]


def test_unknown_things_are_404_and_do_not_leak_internals(client) -> None:
    assert client.post("/api/incidents/inc:nope/investigations").status_code == 404
    assert client.get("/api/investigations/inv-nope").status_code == 404
    run_id = client.post("/api/incidents/inc:bad_deploy/investigations").json()["id"]
    res = client.get(f"/api/investigations/{run_id}/evidence/log:ghost:1")
    assert res.status_code == 404 and "Traceback" not in res.text

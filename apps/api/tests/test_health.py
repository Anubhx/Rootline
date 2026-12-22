from fastapi.testclient import TestClient

from app.db import DbStatus
from app.main import create_app


def make_client(status: DbStatus) -> TestClient:
    app = create_app(db_check=lambda: status)
    return TestClient(app)


def test_liveness_never_touches_the_database() -> None:
    def boom() -> DbStatus:
        raise AssertionError("liveness must not query the database")

    client = TestClient(create_app(db_check=boom))
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "rootline-api"}


def test_readiness_ok_when_db_and_pgvector_present() -> None:
    res = make_client(DbStatus(reachable=True, pgvector=True)).get("/health/ready")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"]["state"] == "ok"
    assert body["checks"]["pgvector"]["state"] == "ok"


def test_readiness_fails_when_db_unreachable() -> None:
    res = make_client(DbStatus(reachable=False, pgvector=False, error="connection refused")).get("/health/ready")
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "failing"
    assert body["checks"]["database"]["state"] == "failing"
    # An unreachable database must never be reported as "pgvector absent = fine".
    assert body["checks"]["pgvector"]["state"] == "unknown"


def test_readiness_fails_when_pgvector_missing() -> None:
    res = make_client(DbStatus(reachable=True, pgvector=False)).get("/health/ready")
    assert res.status_code == 503
    assert res.json()["checks"]["pgvector"]["state"] == "failing"


def test_readiness_does_not_leak_connection_details() -> None:
    res = make_client(DbStatus(reachable=False, pgvector=False, error="postgresql://user:secret@db/x failed")).get(
        "/health/ready"
    )
    assert "secret" not in res.text


def test_a_foreign_host_name_is_refused() -> None:
    client = make_client(DbStatus(reachable=True, pgvector=True))
    assert client.get("/health", headers={"host": "attacker.example"}).status_code == 400
    assert client.get("/health", headers={"host": "localhost:8100"}).status_code == 200


def test_an_oversized_approval_reason_is_refused_before_the_database() -> None:
    client = make_client(DbStatus(reachable=True, pgvector=True))
    res = client.post("/api/approvals/a/decision", json={"decision": "approved", "reason": "x" * 1001})
    assert res.status_code == 422

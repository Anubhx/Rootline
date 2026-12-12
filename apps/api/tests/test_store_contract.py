"""The same behaviour must hold for the in-memory store and for Postgres."""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import timedelta

import psycopg
import pytest

from app.config import get_settings
from app.migrate import migrate
from app.pgstore import PgStore
from app.scenarios import generate
from app.seed import seed_scenario
from app.store import InMemoryStore
from app.tools.gateway import ToolGateway

SLUGS = ["bad_deploy", "missing_telemetry"]


@pytest.fixture(scope="module")
def conn() -> Iterator[psycopg.Connection]:
    try:
        c = psycopg.connect(get_settings().database_url, autocommit=True, connect_timeout=2)
    except psycopg.OperationalError:
        if os.environ.get("ROOTLINE_REQUIRE_DB") == "1":
            raise
        pytest.skip("Postgres not reachable (start it with docker compose up -d db)")
    migrate(c)
    for slug in SLUGS:
        seed_scenario(c, generate(slug))
    yield c
    c.close()


def stores(conn: psycopg.Connection, slug: str):
    s = generate(slug)
    return s, {"memory": InMemoryStore(s), "postgres": PgStore(conn, slug)}


@pytest.mark.parametrize("kind", ["memory", "postgres"])
@pytest.mark.parametrize("slug", SLUGS)
def test_gateway_results_match_across_stores(conn, slug: str, kind: str) -> None:
    s, all_stores = stores(conn, slug)
    ref = ToolGateway(all_stores["memory"])
    got = ToolGateway(all_stores[kind])
    start, end = s.window_start, s.alert.fired_at
    calls = [
        ("get_logs", dict(service="checkout", start=start, end=end, limit=200)),
        ("get_logs", dict(service="checkout", start=start, end=end, level="ERROR")),
        ("get_logs", dict(service="payments", start=start, end=end, contains="REQUEST")),
        ("get_metrics", dict(service="checkout", metric="error_rate", start=start, end=end)),
        ("get_traces", dict(service="checkout", start=start, end=end, status="error", limit=20)),
        ("get_deployments", dict(service="checkout", start=start, end=end)),
        ("get_logs", dict(service="checkout", start=end - timedelta(minutes=5), end=end)),
        ("get_service", dict(service="checkout")),
        ("get_logs", dict(service="ghost", start=start, end=end)),
    ]
    for tool, kw in calls:
        assert got.call(tool, **kw).model_dump() == ref.call(tool, **kw).model_dump(), (tool, kw)


def test_postgres_store_keeps_missing_telemetry_distinct(conn) -> None:
    s, all_stores = stores(conn, "missing_telemetry")
    gw = ToolGateway(all_stores["postgres"])
    res = gw.call(
        "get_logs",
        service="checkout",
        start=s.alert.fired_at - timedelta(minutes=5),
        end=s.alert.fired_at,
    )
    assert res.status == "no_coverage"


def test_every_documented_table_exists(conn) -> None:
    expected = {
        "services",
        "incidents",
        "telemetry_logs",
        "telemetry_metrics",
        "telemetry_spans",
        "deployments",
        "commits",
        "investigations",
        "evidence",
        "hypotheses",
        "hypothesis_evidence",
        "documents",
        "chunks",
        "approvals",
        "audit_events",
        "llm_cache",
        "eval_runs",
    }
    have = {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
    assert expected <= have


def test_migrations_are_idempotent(conn) -> None:
    assert migrate(conn) == []


def test_reseeding_replaces_instead_of_duplicating(conn) -> None:
    s = generate("bad_deploy")
    seed_scenario(conn, s)
    n = conn.execute("SELECT count(*) FROM telemetry_logs WHERE scenario='bad_deploy'").fetchone()[0]
    assert n == len(s.logs)


def test_pgvector_column_accepts_an_embedding(conn) -> None:
    with conn.transaction():
        conn.execute("INSERT INTO documents VALUES ('d1', NULL, 't', 'runbook') ON CONFLICT DO NOTHING")
        vec = "[" + ",".join(["0.1"] * 768) + "]"
        conn.execute(
            "INSERT INTO chunks VALUES ('c-test', 'd1', NULL, 'h', 'x', %s::vector) ON CONFLICT DO NOTHING",
            (vec,),
        )
        row = conn.execute("SELECT embedding <=> %s::vector FROM chunks WHERE id='c-test'", (vec,)).fetchone()
        assert row[0] == pytest.approx(0.0, abs=1e-6)
        conn.execute("DELETE FROM chunks WHERE id='c-test'")

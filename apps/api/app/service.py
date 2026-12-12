"""Runs investigations against the database and stores the results."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row

from app.agent.graph import AgentDeps, investigate
from app.config import Settings
from app.domain import Alert
from app.llm.cache import FileCache
from app.llm.client import GeminiClient
from app.llm.router import KeyConfig, LLMRouter, ModelNames
from app.pgstore import PgStore


class NotFound(Exception):
    pass


def make_router(settings: Settings) -> LLMRouter | None:
    """None means offline: no model is consulted. Misconfiguration also means offline, never a crash."""
    if settings.llm_mode == "off":
        return None
    try:
        models = ModelNames.from_env()
    except Exception:  # noqa: BLE001
        return None
    cache = FileCache(Path(settings.llm_cache_dir))
    if settings.llm_mode == "replay":
        return LLMRouter(GeminiClient(), models, [], cache=cache, mode="replay")
    if not settings.gemini_api_key:
        return None
    return LLMRouter(GeminiClient(), models, [KeyConfig(settings.gemini_project, settings.gemini_api_key)], cache=cache)


def _incident(conn: psycopg.Connection, incident_id: str) -> dict[str, Any]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM incidents WHERE id=%s", (incident_id,))
        row = cur.fetchone()
    if not row:
        raise NotFound(incident_id)
    return row


def list_incidents(conn: psycopg.Connection) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT i.id, i.scenario, i.service, i.severity, i.status, i.started_at, i.summary, s.title"
            " FROM incidents i JOIN scenarios s ON s.slug = i.scenario ORDER BY s.number"
        )
        return [{**r, "started_at": r["started_at"].isoformat()} for r in cur.fetchall()]


def get_incident(conn: psycopg.Connection, incident_id: str) -> dict[str, Any]:
    r = _incident(conn, incident_id)
    return {
        **{k: r[k] for k in ("id", "scenario", "service", "severity", "status", "summary")},
        "started_at": r["started_at"].isoformat(),
        "alert": r["alert_payload"],
    }


def run_investigation(conn: psycopg.Connection, settings: Settings, incident_id: str) -> dict[str, Any]:
    inc = _incident(conn, incident_id)
    alert = Alert(**inc["alert_payload"])
    router = make_router(settings)
    deps = AgentDeps(PgStore(conn, inc["scenario"]), alert, router)
    run_id = f"inv-{uuid.uuid4().hex[:12]}"
    with PostgresSaver.from_conn_string(settings.database_url) as saver:
        saver.setup()
        state = investigate(deps, checkpointer=saver, thread_id=run_id)
    result = json.loads(json.dumps(state, default=str))
    conn.execute("UPDATE incidents SET status='investigating' WHERE id=%s", (incident_id,))
    conn.execute(
        "INSERT INTO investigations (id, incident_id, thread_id, status, models, call_count, result, mode)"
        " VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            run_id,
            incident_id,
            run_id,
            state["status"],
            json.dumps(state["llm"]["models"]),
            state["llm"]["calls_used"],
            json.dumps(result),
            state["mode"],
        ),
    )
    return {"id": run_id, "status": state["status"]}


def get_investigation(conn: psycopg.Connection, run_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT result FROM investigations WHERE id=%s", (run_id,)).fetchone()
    if not row:
        raise NotFound(run_id)
    res = dict(row[0])
    res.pop("records", None)  # raw records are served one at a time, on request
    return {"id": run_id, **res}


def get_evidence(conn: psycopg.Connection, run_id: str, evidence_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT result FROM investigations WHERE id=%s", (run_id,)).fetchone()
    if not row:
        raise NotFound(run_id)
    rec = row[0]["records"].get(evidence_id)
    if rec is None:
        raise NotFound(evidence_id)
    return {"id": evidence_id, "record": rec}

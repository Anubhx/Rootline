"""Runs investigations against the database and stores the results."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row

from app.agent.graph import AgentDeps, build_graph, investigate
from app.approvals import PgApprovals, SimulatedAdapter
from app.config import Settings
from app.domain import Alert
from app.llm.cache import FileCache
from app.llm.client import GeminiClient
from app.llm.router import KeyConfig, LLMRouter, ModelNames
from app.pgstore import PgStore
from app.rag.search import PgRetriever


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


def _deps(conn: psycopg.Connection, settings: Settings, incident_id: str) -> tuple[AgentDeps, PgApprovals]:
    inc = _incident(conn, incident_id)
    ap = PgApprovals(conn, SimulatedAdapter())
    deps = AgentDeps(
        PgStore(conn, inc["scenario"]), Alert(**inc["alert_payload"]), make_router(settings), PgRetriever(conn), ap
    )
    return deps, ap


def _save(conn: psycopg.Connection, run_id: str, state: dict[str, Any]) -> None:
    state = {k: v for k, v in state.items() if k != "__interrupt__"}
    result = json.loads(json.dumps(state, default=str))
    conn.execute(
        "UPDATE investigations SET status=%s, models=%s, call_count=%s, result=%s, mode=%s WHERE id=%s",
        (
            state["status"],
            json.dumps(state["llm"]["models"]),
            state["llm"]["calls_used"],
            json.dumps(result),
            state["mode"],
            run_id,
        ),
    )


def run_investigation(
    conn: psycopg.Connection, settings: Settings, incident_id: str, actor: str = "demo-user"
) -> dict[str, Any]:
    deps, ap = _deps(conn, settings, incident_id)
    run_id = f"inv-{uuid.uuid4().hex[:12]}"
    # The row must exist first: approvals reference it, and the graph may pause on one.
    conn.execute(
        "INSERT INTO investigations (id, incident_id, thread_id, status) VALUES (%s,%s,%s,'running')",
        (run_id, incident_id, run_id),
    )
    conn.execute("UPDATE incidents SET status='investigating' WHERE id=%s", (incident_id,))
    ap.log(run_id, actor, "investigation_started", {"incident_id": incident_id})
    with PostgresSaver.from_conn_string(settings.database_url) as saver:
        saver.setup()
        state = investigate(deps, checkpointer=saver, thread_id=run_id)
    for a in state["tool_audit"]:  # every tool call, including refused ones, is on the record
        ap.log(
            run_id,
            "investigator",
            "tool_call",
            {"tool": a["tool"], "status": a["status"], "error": a["error"], "records": a["n_records"]},
        )
    _save(conn, run_id, state)
    return {"id": run_id, "status": state["status"]}


def get_investigation(conn: psycopg.Connection, run_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT result FROM investigations WHERE id=%s", (run_id,)).fetchone()
    if not row or row[0] is None:
        raise NotFound(run_id)
    res = dict(row[0])
    res.pop("records", None)  # raw records are served one at a time, on request
    approvals = PgApprovals(conn, SimulatedAdapter()).for_run(run_id)
    res["approval_rows"] = [
        {
            "id": a["id"],
            "decision": a["decision"],
            "actor": a["actor"],
            "reason": a["reason"],
            "title": a["proposal"]["title"],
            "risk": a["proposal"]["risk"],
            "rollback_path": a["proposal"]["rollback_path"],
            "evidence_ids": a["proposal"]["evidence_ids"],
            "executed": a["executed_at"] is not None,
            "requested_at": a["requested_at"].isoformat(),
        }
        for a in approvals
    ]
    return {"id": run_id, **res}


def decide_approval(
    conn: psycopg.Connection, settings: Settings, approval_id: str, decision: str, *, actor: str, role: str, reason: str
) -> dict[str, Any]:
    ap = PgApprovals(conn, SimulatedAdapter())
    row = ap.decide(approval_id, decision, actor=actor, role=role, reason=reason)
    run_id = row["investigation_id"]
    pending = [a for a in ap.for_run(run_id) if a["decision"] == "pending"]
    status = "awaiting_approval"
    if not pending:  # the last decision resumes the paused graph; approved actions run inside it
        inv = conn.execute("SELECT incident_id FROM investigations WHERE id=%s", (run_id,)).fetchone()
        deps, _ = _deps(conn, settings, inv[0])
        with PostgresSaver.from_conn_string(settings.database_url) as saver:
            final = build_graph(deps, checkpointer=saver).invoke(
                Command(resume=True), {"configurable": {"thread_id": run_id}}
            )
        _save(conn, run_id, final)
        status = final["status"]
    return {"approval_id": approval_id, "decision": decision, "run_id": run_id, "run_status": status}


def get_audit(conn: psycopg.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = PgApprovals(conn, SimulatedAdapter()).audit(run_id)
    if not rows and not conn.execute("SELECT 1 FROM investigations WHERE id=%s", (run_id,)).fetchone():
        raise NotFound(run_id)
    return [
        {"event_type": r["event_type"], "actor": r["actor"], "detail": r["detail"], "ts": r["ts"].isoformat()}
        for r in rows
    ]


def get_evidence(conn: psycopg.Connection, run_id: str, evidence_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT result FROM investigations WHERE id=%s", (run_id,)).fetchone()
    if not row:
        raise NotFound(run_id)
    rec = row[0]["records"].get(evidence_id)
    if rec is None:
        raise NotFound(evidence_id)
    return {"id": evidence_id, "record": rec}

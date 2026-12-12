from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app import service
from app.config import get_settings
from app.db import DbStatus, check_database

State = Literal["ok", "failing", "unknown"]


class Liveness(BaseModel):
    status: Literal["ok"]
    service: str


class Check(BaseModel):
    state: State
    detail: str


class Readiness(BaseModel):
    status: Literal["ok", "failing"]
    checks: dict[str, Check]


_SAFE_ERROR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")


def _safe_error(error: str | None) -> str:
    """Only a bare exception class name may reach the response body."""
    return error if error and _SAFE_ERROR.match(error) else "error"


def build_readiness(db: DbStatus) -> Readiness:
    # Error text from the driver can contain connection strings, so only a
    # fixed, safe description is returned. The exception class name is enough.
    if not db.reachable:
        database = Check(state="failing", detail=f"unreachable ({_safe_error(db.error)})")
        # Unknown, not ok: we could not ask, and silence is not a pass.
        pgvector = Check(state="unknown", detail="not checked: database unreachable")
    else:
        database = Check(state="ok", detail="reachable")
        pgvector = (
            Check(state="ok", detail="extension installed")
            if db.pgvector
            else Check(state="failing", detail="extension not installed")
        )
    healthy = database.state == "ok" and pgvector.state == "ok"
    return Readiness(
        status="ok" if healthy else "failing",
        checks={"database": database, "pgvector": pgvector},
    )


def create_app(db_check: Callable[[], DbStatus] = check_database) -> FastAPI:
    app = FastAPI(title="Rootline API", version="0.0.1")
    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=Liveness)
    def liveness() -> Liveness:
        return Liveness(status="ok", service="rootline-api")

    @app.get("/health/ready", response_model=Readiness)
    def readiness(response: Response) -> Readiness:
        result = build_readiness(db_check())
        if result.status != "ok":
            response.status_code = 503
        return result

    def with_db(fn, *args):  # type: ignore[no-untyped-def]
        try:
            with psycopg.connect(
                settings.database_url, autocommit=True, connect_timeout=settings.db_connect_timeout_s
            ) as c:
                return fn(c, *args)
        except service.NotFound as exc:
            raise HTTPException(404, f"not found: {exc}") from None
        except psycopg.OperationalError:
            raise HTTPException(503, "database unavailable") from None

    @app.get("/api/incidents")
    def incidents():  # type: ignore[no-untyped-def]
        return with_db(service.list_incidents)

    @app.get("/api/incidents/{incident_id}")
    def incident(incident_id: str):  # type: ignore[no-untyped-def]
        return with_db(service.get_incident, incident_id)

    @app.post("/api/incidents/{incident_id}/investigations", status_code=201)
    def start(incident_id: str):  # type: ignore[no-untyped-def]
        return with_db(service.run_investigation, settings, incident_id)

    @app.get("/api/investigations/{run_id}")
    def investigation(run_id: str):  # type: ignore[no-untyped-def]
        return with_db(service.get_investigation, run_id)

    @app.get("/api/investigations/{run_id}/evidence/{evidence_id}")
    def evidence(run_id: str, evidence_id: str):  # type: ignore[no-untyped-def]
        return with_db(service.get_evidence, run_id, evidence_id)

    @app.get("/api/investigations/{run_id}/events")
    def events(run_id: str):  # type: ignore[no-untyped-def]
        state = with_db(service.get_investigation, run_id)

        def stream():  # type: ignore[no-untyped-def]
            for e in state["events"]:
                yield f"id: {e['seq']}\nevent: {e['type']}\ndata: {json.dumps(e)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    return app


app = create_app()

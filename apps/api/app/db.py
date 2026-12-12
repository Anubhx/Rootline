from __future__ import annotations

from dataclasses import dataclass

import psycopg

from app.config import get_settings


@dataclass(frozen=True)
class DbStatus:
    reachable: bool
    pgvector: bool
    error: str | None = None


def check_database() -> DbStatus:
    """Probe Postgres and the pgvector extension. Never raises."""
    settings = get_settings()
    try:
        with psycopg.connect(
            settings.database_url, connect_timeout=settings.db_connect_timeout_s
        ) as conn:
            row = conn.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            ).fetchone()
            return DbStatus(reachable=True, pgvector=bool(row and row[0]))
    except Exception as exc:  # noqa: BLE001 - a probe must report, not crash
        return DbStatus(reachable=False, pgvector=False, error=type(exc).__name__)

"""Minimal forward-only migration runner. Each file runs once, in name order."""

from __future__ import annotations

from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def migrate(conn: psycopg.Connection) -> list[str]:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz DEFAULT now())"
    )
    applied = {r[0] for r in conn.execute("SELECT name FROM schema_migrations").fetchall()}
    ran: list[str] = []
    for path in sorted(MIGRATIONS.glob("*.sql")):
        if path.name in applied:
            continue
        with conn.transaction():
            conn.execute(path.read_text())
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
        ran.append(path.name)
    return ran


if __name__ == "__main__":
    from app.config import get_settings

    with psycopg.connect(get_settings().database_url, autocommit=True) as c:
        print("applied:", migrate(c) or "nothing to do")

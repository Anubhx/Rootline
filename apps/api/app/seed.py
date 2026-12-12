"""Load seeded scenarios into Postgres. Idempotent: re-seeding replaces a scenario."""

from __future__ import annotations

import psycopg

from app.domain import Scenario
from app.scenarios import generate_all


def seed_scenario(conn: psycopg.Connection, s: Scenario) -> None:
    with conn.transaction():
        conn.execute("DELETE FROM scenarios WHERE slug = %s", (s.slug,))
        conn.execute(
            "INSERT INTO scenarios VALUES (%s,%s,%s,%s,%s)",
            (s.slug, s.number, s.title, s.window_start, s.window_end),
        )
        conn.execute("INSERT INTO scenario_truth VALUES (%s,%s)", (s.slug, s.truth.model_dump_json()))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO services VALUES (%s,%s,%s,%s)",
                [(s.slug, v.name, v.owner, list(v.dependencies)) for v in s.services],
            )
            a = s.alert
            cur.execute(
                "INSERT INTO incidents (id, scenario, service, severity, started_at, summary, alert_payload)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (
                    f"inc:{s.slug}",
                    s.slug,
                    a.service,
                    a.severity,
                    a.fired_at,
                    a.summary,
                    a.model_dump_json(),
                ),
            )
            cur.executemany(
                "INSERT INTO telemetry_logs VALUES (%s,%s,%s,%s,%s,%s,%s)",
                [(s.slug, r.id, r.service, r.ts, r.level, r.message, r.trace_id) for r in s.logs],
            )
            cur.executemany(
                "INSERT INTO telemetry_metrics VALUES (%s,%s,%s,%s,%s,%s)",
                [(s.slug, m.id, m.service, m.metric, m.ts, m.value) for m in s.metrics],
            )
            cur.executemany(
                "INSERT INTO telemetry_spans VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [
                    (
                        s.slug,
                        p.id,
                        p.trace_id,
                        p.service,
                        p.name,
                        p.ts,
                        p.duration_ms,
                        p.status,
                        p.parent_id,
                    )
                    for p in s.spans
                ],
            )
            cur.executemany(
                "INSERT INTO deployments VALUES (%s,%s,%s,%s,%s,%s,%s)",
                [(s.slug, d.id, d.service, d.ts, d.version, d.commit_sha, d.kind) for d in s.deployments],
            )
            cur.executemany(
                "INSERT INTO commits VALUES (%s,%s,%s,%s,%s,%s,%s)",
                [(s.slug, c.sha, c.service, c.ts, c.author, c.message, list(c.files)) for c in s.commits],
            )
            cur.executemany(
                "INSERT INTO coverage VALUES (%s,%s,%s,%s,%s)",
                [(s.slug, c.service, c.source, c.start, c.end) for c in s.coverage],
            )


def seed_all(conn: psycopg.Connection) -> int:
    scenarios = generate_all()
    for s in scenarios:
        seed_scenario(conn, s)
    return len(scenarios)


if __name__ == "__main__":
    from app.config import get_settings
    from app.migrate import migrate

    with psycopg.connect(get_settings().database_url, autocommit=True) as c:
        migrate(c)
        print("seeded scenarios:", seed_all(c))
        from app.rag.index import ingest

        print("indexed passages:", ingest(c))

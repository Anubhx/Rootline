"""Postgres-backed TelemetryStore. Read-only: it only ever issues SELECTs."""

from __future__ import annotations

from datetime import datetime

import psycopg
from psycopg.rows import dict_row

from app.domain import Commit, Deployment, LogRecord, MetricPoint, Service, Source, Span
from app.store import CoverageState, coverage_state


class PgStore:
    def __init__(self, conn: psycopg.Connection, scenario: str) -> None:
        self._c = conn
        self._sc = scenario

    def _q(self, sql: str, *params: object) -> list[dict]:
        with self._c.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def service_names(self) -> tuple[str, ...]:
        rows = self._q("SELECT name FROM services WHERE scenario=%s ORDER BY name", self._sc)
        return tuple(r["name"] for r in rows)

    def get_service(self, name: str) -> Service | None:
        rows = self._q("SELECT * FROM services WHERE scenario=%s AND name=%s", self._sc, name)
        if not rows:
            return None
        r = rows[0]
        return Service(name=r["name"], owner=r["owner"], dependencies=tuple(r["dependencies"]))

    def coverage(self, service: str, source: Source, start: datetime, end: datetime) -> CoverageState:
        rows = self._q(
            "SELECT start_ts, end_ts FROM coverage WHERE scenario=%s AND service=%s AND source=%s",
            self._sc,
            service,
            source,
        )
        return coverage_state([(r["start_ts"], r["end_ts"]) for r in rows], start, end)

    def logs(self, service, start, end, level, contains, limit):  # type: ignore[no-untyped-def]
        rows = self._q(
            "SELECT id, service, ts, level, message, trace_id FROM telemetry_logs"
            " WHERE scenario=%s AND service=%s AND ts BETWEEN %s AND %s"
            " AND (%s::text IS NULL OR level=%s)"
            " AND (%s::text IS NULL OR position(lower(%s) in lower(message)) > 0)"
            " ORDER BY ts, id LIMIT %s",
            self._sc,
            service,
            start,
            end,
            level,
            level,
            contains,
            contains,
            limit + 1,
        )
        return [LogRecord(**r) for r in rows[:limit]], len(rows) > limit

    def metric_names(self) -> tuple[str, ...]:
        rows = self._q("SELECT DISTINCT metric FROM telemetry_metrics WHERE scenario=%s ORDER BY 1", self._sc)
        return tuple(r["metric"] for r in rows)

    def metrics(self, service, metric, start, end):  # type: ignore[no-untyped-def]
        rows = self._q(
            "SELECT id, service, metric, ts, value FROM telemetry_metrics"
            " WHERE scenario=%s AND service=%s AND metric=%s AND ts BETWEEN %s AND %s ORDER BY ts",
            self._sc,
            service,
            metric,
            start,
            end,
        )
        return [MetricPoint(**r) for r in rows]

    def spans(self, service, start, end, status, limit):  # type: ignore[no-untyped-def]
        rows = self._q(
            "SELECT id, trace_id, service, name, ts, duration_ms, status, parent_id FROM telemetry_spans"
            " WHERE scenario=%s AND service=%s AND ts BETWEEN %s AND %s"
            " AND (%s::text IS NULL OR status=%s) ORDER BY ts, id LIMIT %s",
            self._sc,
            service,
            start,
            end,
            status,
            status,
            limit + 1,
        )
        return [Span(**r) for r in rows[:limit]], len(rows) > limit

    def deployments(self, service, start, end):  # type: ignore[no-untyped-def]
        rows = self._q(
            "SELECT id, service, ts, version, commit_sha, kind FROM deployments"
            " WHERE scenario=%s AND service=%s AND ts BETWEEN %s AND %s ORDER BY ts",
            self._sc,
            service,
            start,
            end,
        )
        return [Deployment(**r) for r in rows]

    def commits(self, service, sha, start, end):  # type: ignore[no-untyped-def]
        if sha is not None:
            rows = self._q(
                "SELECT * FROM commits WHERE scenario=%s AND service=%s AND sha=%s",
                self._sc,
                service,
                sha,
            )
        elif start is not None and end is not None:
            rows = self._q(
                "SELECT * FROM commits WHERE scenario=%s AND service=%s AND ts BETWEEN %s AND %s ORDER BY ts",
                self._sc,
                service,
                start,
                end,
            )
        else:
            rows = []
        return [
            Commit(
                sha=r["sha"],
                service=r["service"],
                ts=r["ts"],
                author=r["author"],
                message=r["message"],
                files=tuple(r["files"]),
            )
            for r in rows
        ]

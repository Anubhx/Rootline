"""Read-only telemetry stores. Filtering and ordering happen here, in code, never in the model."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Protocol

from app.domain import (
    Commit,
    Deployment,
    LogRecord,
    MetricPoint,
    Scenario,
    Service,
    Source,
    Span,
)

CoverageState = Literal["full", "partial", "none"]


class TelemetryStore(Protocol):
    def get_service(self, name: str) -> Service | None: ...
    def service_names(self) -> tuple[str, ...]: ...
    def coverage(self, service: str, source: Source, start: datetime, end: datetime) -> CoverageState: ...
    def logs(
        self,
        service: str,
        start: datetime,
        end: datetime,
        level: str | None,
        contains: str | None,
        limit: int,
    ) -> tuple[list[LogRecord], bool]: ...
    def metrics(self, service: str, metric: str, start: datetime, end: datetime) -> list[MetricPoint]: ...
    def metric_names(self) -> tuple[str, ...]: ...
    def spans(
        self, service: str, start: datetime, end: datetime, status: str | None, limit: int
    ) -> tuple[list[Span], bool]: ...
    def deployments(self, service: str, start: datetime, end: datetime) -> list[Deployment]: ...
    def commits(self, service: str, sha: str | None, start: datetime | None, end: datetime | None) -> list[Commit]: ...


def coverage_state(intervals: list[tuple[datetime, datetime]], start: datetime, end: datetime) -> CoverageState:
    """Compare the requested window with the collected intervals."""
    covered = 0.0
    for a, b in sorted(intervals):
        lo, hi = max(a, start), min(b, end)
        if hi > lo:
            covered += (hi - lo).total_seconds()
    total = (end - start).total_seconds()
    if covered <= 0:
        return "none"
    return "full" if covered >= total else "partial"


class InMemoryStore:
    def __init__(self, scenario: Scenario) -> None:
        self._s = scenario

    def service_names(self) -> tuple[str, ...]:
        return tuple(s.name for s in self._s.services)

    def get_service(self, name: str) -> Service | None:
        return next((s for s in self._s.services if s.name == name), None)

    def coverage(self, service: str, source: Source, start: datetime, end: datetime) -> CoverageState:
        spans = [(c.start, c.end) for c in self._s.coverage if c.service == service and c.source == source]
        return coverage_state(spans, start, end)

    def logs(self, service, start, end, level, contains, limit):  # type: ignore[no-untyped-def]
        needle = contains.lower() if contains else None
        rows = sorted(
            (
                r
                for r in self._s.logs
                if r.service == service
                and start <= r.ts <= end
                and (level is None or r.level == level)
                and (needle is None or needle in r.message.lower())
            ),
            key=lambda r: (r.ts, r.id),
        )
        return rows[:limit], len(rows) > limit

    def metric_names(self) -> tuple[str, ...]:
        return tuple(sorted({m.metric for m in self._s.metrics}))

    def metrics(self, service, metric, start, end):  # type: ignore[no-untyped-def]
        return sorted(
            (m for m in self._s.metrics if m.service == service and m.metric == metric and start <= m.ts <= end),
            key=lambda m: m.ts,
        )

    def spans(self, service, start, end, status, limit):  # type: ignore[no-untyped-def]
        rows = sorted(
            (
                sp
                for sp in self._s.spans
                if sp.service == service and start <= sp.ts <= end and (status is None or sp.status == status)
            ),
            key=lambda sp: (sp.ts, sp.id),
        )
        return rows[:limit], len(rows) > limit

    def deployments(self, service, start, end):  # type: ignore[no-untyped-def]
        return sorted(
            (d for d in self._s.deployments if d.service == service and start <= d.ts <= end),
            key=lambda d: d.ts,
        )

    def commits(self, service, sha, start, end):  # type: ignore[no-untyped-def]
        rows = [c for c in self._s.commits if c.service == service]
        if sha is not None:
            return [c for c in rows if c.sha == sha]
        return sorted(
            (c for c in rows if start is not None and end is not None and start <= c.ts <= end),
            key=lambda c: c.ts,
        )

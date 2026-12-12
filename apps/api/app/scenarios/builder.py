"""Deterministic telemetry builder. No wall clock, no global randomness."""

from __future__ import annotations

import hashlib
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.domain import (
    Alert,
    Commit,
    Coverage,
    Deployment,
    LogRecord,
    MetricPoint,
    Scenario,
    Service,
    Span,
    Truth,
)
from app.redact import redact

BASE = datetime(2026, 3, 10, 13, 0, tzinfo=UTC)
MINUTES = 90  # window is 13:00 to 14:30
ALERT_MINUTE = 60

SERVICES = (
    Service(name="checkout", owner="team-checkout", dependencies=("payments", "inventory")),
    Service(name="payments", owner="team-payments"),
    Service(name="inventory", owner="team-inventory"),
    Service(name="orders-worker", owner="team-orders", dependencies=("inventory",)),
)

# (baseline, jitter fraction)
BASELINE: dict[str, dict[str, tuple[float, float]]] = {
    "checkout": {
        "error_rate": (0.004, 0.2),
        "latency_p95_ms": (180, 0.05),
        "rps": (120, 0.05),
        "cpu_pct": (35, 0.05),
        "memory_mb": (512, 0.01),
        "db_pool_in_use": (8, 0.1),
        "db_pool_max": (20, 0.0),
    },
    "payments": {
        "error_rate": (0.002, 0.2),
        "latency_p95_ms": (120, 0.05),
        "rps": (90, 0.05),
        "cpu_pct": (30, 0.05),
        "memory_mb": (400, 0.01),
    },
    "inventory": {
        "error_rate": (0.002, 0.2),
        "latency_p95_ms": (60, 0.05),
        "rps": (110, 0.05),
        "cpu_pct": (25, 0.05),
        "memory_mb": (350, 0.01),
    },
    "orders-worker": {
        "error_rate": (0.001, 0.2),
        "latency_p95_ms": (90, 0.05),
        "rps": (40, 0.05),
        "cpu_pct": (40, 0.05),
        "memory_mb": (450, 0.01),
        "queue_depth": (20, 0.2),
        "enqueued_per_min": (100, 0.05),
        "processed_per_min": (100, 0.03),
    },
}

SOURCES = ("logs", "metrics", "traces", "deployments", "commits")


def at(minute: float) -> datetime:
    return BASE + timedelta(minutes=minute)


def sha_for(slug: str, text: str) -> str:
    return hashlib.sha1(f"{slug}:{text}".encode()).hexdigest()[:7]


@dataclass
class Draft:
    """What truth functions see: finished, ID-assigned records."""

    logs: list[LogRecord]
    metrics: list[MetricPoint]
    spans: list[Span]
    deployments: list[Deployment]
    commits: list[Commit]

    def first_log(self, service: str, level: str, contains: str = "") -> LogRecord:
        return next(r for r in self.logs if r.service == service and r.level == level and contains in r.message)

    def metric_at(self, service: str, metric: str, minute: int) -> MetricPoint:
        return next(m for m in self.metrics if m.service == service and m.metric == metric and m.ts == at(minute))


@dataclass
class Builder:
    number: int
    slug: str
    title: str
    rng: random.Random = field(init=False)
    series: dict[tuple[str, str], list[float]] = field(default_factory=dict)
    raw_logs: list[tuple[datetime, str, str, str, str | None]] = field(default_factory=list)
    deployments: list[Deployment] = field(default_factory=list)
    commits: list[Commit] = field(default_factory=list)
    coverage_cut: dict[tuple[str, str], datetime] = field(default_factory=dict)
    span_hook: Callable[[int, dict[str, tuple[float, str]]], None] | None = None

    def __post_init__(self) -> None:
        self.rng = random.Random(f"rootline:{self.slug}:v1")
        for svc, metrics in BASELINE.items():
            for name, (base, jitter) in metrics.items():
                self.series[(svc, name)] = [base * (1 + self.rng.uniform(-jitter, jitter)) for _ in range(MINUTES + 1)]
        for svc in (s.name for s in SERVICES):
            for minute in range(0, MINUTES + 1, 2):
                self.log(minute, svc, "INFO", "request completed status=200", f"tr{minute:03d}0")

    # ---- metrics -----------------------------------------------------------------
    def set(self, svc: str, metric: str, minute: int, value: float) -> None:
        self.series[(svc, metric)][minute] = value

    def ramp(self, svc: str, metric: str, m0: int, m1: int, v0: float, v1: float) -> None:
        """Linear ramp from v0 at m0 to v1 at m1, holding v1 afterwards."""
        s = self.series[(svc, metric)]
        for m in range(m0, MINUTES + 1):
            frac = min(1.0, (m - m0) / max(1, m1 - m0))
            s[m] = v0 + (v1 - v0) * frac

    def level(self, svc: str, metric: str, m0: int, value: float, m1: int = MINUTES) -> None:
        for m in range(m0, m1 + 1):
            self.series[(svc, metric)][m] = value * (1 + self.rng.uniform(-0.03, 0.03))

    # ---- logs --------------------------------------------------------------------
    def log(self, minute: float, svc: str, level: str, message: str, trace: str | None = None) -> None:
        self.raw_logs.append((at(minute), svc, level, redact(message), trace))

    def burst(self, svc: str, m0: int, m1: int, per_min: int, level: str, message: str) -> None:
        for m in range(m0, m1 + 1):
            for k in range(per_min):
                self.log(m + (k + 1) / (per_min + 1) * 0.9, svc, level, message, f"tr{m:03d}{k % 2}")

    # ---- changes -----------------------------------------------------------------
    def deploy(
        self,
        svc: str,
        minute: float,
        version: str,
        message: str,
        files: tuple[str, ...],
        kind: str = "code",
        author: str = "dev",
    ) -> Deployment:
        sha = sha_for(self.slug, f"{svc}:{version}:{message}")
        self.commits.append(
            Commit(
                sha=sha,
                service=svc,
                ts=at(minute - 20),
                author=author,
                message=message,
                files=files,
            )
        )
        d = Deployment(
            id=f"dep:{svc}:{version}",
            service=svc,
            ts=at(minute),
            version=version,
            commit_sha=sha,
            kind=kind,  # type: ignore[arg-type]
        )
        self.deployments.append(d)
        return d

    def stop_collecting(self, svc: str, sources: tuple[str, ...], minute: int) -> None:
        for s in sources:
            self.coverage_cut[(svc, s)] = at(minute)

    # ---- build -------------------------------------------------------------------
    def build(self, alert: Alert, truth_fn: Callable[[Draft], Truth]) -> Scenario:
        cut = self.coverage_cut
        window_start, window_end = at(0), at(MINUTES)

        def collected(svc: str, source: str, ts: datetime) -> bool:
            return (svc, source) not in cut or ts < cut[(svc, source)]

        logs: list[LogRecord] = []
        counters: dict[str, int] = {}
        for ts, svc, level, msg, trace in sorted(self.raw_logs, key=lambda r: (r[0], r[1])):
            if not collected(svc, "logs", ts):
                continue
            counters[svc] = counters.get(svc, 0) + 1
            logs.append(
                LogRecord(
                    id=f"log:{svc}:{counters[svc]:05d}",
                    service=svc,
                    ts=ts,
                    level=level,  # type: ignore[arg-type]
                    message=msg,
                    trace_id=trace,
                )
            )

        metrics = [
            MetricPoint(
                id=f"met:{svc}:{name}:{m:03d}",
                service=svc,
                metric=name,
                ts=at(m),
                value=round(v, 4),
            )
            for (svc, name), values in sorted(self.series.items())
            for m, v in enumerate(values)
            if collected(svc, "metrics", at(m))
        ]

        spans: list[Span] = []
        for m in range(MINUTES):
            for k in range(2):
                base = {
                    "checkout": (self.series[("checkout", "latency_p95_ms")][m], "ok"),
                    "payments": (self.series[("payments", "latency_p95_ms")][m], "ok"),
                    "inventory": (self.series[("inventory", "latency_p95_ms")][m], "ok"),
                }
                if self.span_hook:
                    self.span_hook(m, base)
                trace = f"tr{m:03d}{k}"
                ts = at(m) + timedelta(seconds=10 + 20 * k)
                parent = f"span:{trace}:checkout"
                for svc, name in (
                    ("checkout", "POST /checkout"),
                    ("payments", "charge"),
                    ("inventory", "reserve"),
                ):
                    if not collected(svc, "traces", ts):
                        continue
                    dur, status = base[svc]
                    spans.append(
                        Span(
                            id=f"span:{trace}:{svc}",
                            trace_id=trace,
                            service=svc,
                            name=name,
                            ts=ts,
                            duration_ms=round(dur, 1),
                            status=status,  # type: ignore[arg-type]
                            parent_id=None if svc == "checkout" else parent,
                        )
                    )

        deployments = sorted(self.deployments, key=lambda d: d.ts)
        commits = sorted(self.commits, key=lambda c: c.ts)
        draft = Draft(logs, metrics, spans, deployments, commits)

        coverage: list[Coverage] = []
        for svc in (s.name for s in SERVICES):
            for source in SOURCES:
                end = cut.get((svc, source), window_end)
                coverage.append(Coverage(service=svc, source=source, start=window_start, end=end))  # type: ignore[arg-type]

        return Scenario(
            number=self.number,
            slug=self.slug,
            title=self.title,
            window_start=window_start,
            window_end=window_end,
            alert=alert,
            services=SERVICES,
            logs=tuple(logs),
            metrics=tuple(metrics),
            spans=tuple(spans),
            deployments=tuple(deployments),
            commits=tuple(commits),
            coverage=tuple(coverage),
            truth=truth_fn(draft),
        )


def make_alert(slug: str, service: str, severity: str, summary: str, metric: str, threshold: float) -> Alert:
    return Alert(
        id=f"alert:{slug}",
        service=service,
        fired_at=at(ALERT_MINUTE),
        severity=severity,  # type: ignore[arg-type]
        summary=summary,
        metric=metric,
        threshold=threshold,
    )

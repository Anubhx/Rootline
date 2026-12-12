"""Builds the ordered story of an incident from facts the tools returned."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime

from app.analysis.models import TimelineEvent
from app.domain import Deployment, LogRecord, MetricPoint

_RESTART_WORDS = ("oomkilled", "restarted")
_ORDER = {"deploy": 0, "telemetry_gap": 1, "metric_onset": 2, "first_error": 3, "restart": 4, "alert": 5}


def build_timeline(
    *,
    service: str,
    fired_at: datetime,
    alert_id: str,
    deploys: Sequence[Deployment],
    onsets: Sequence[MetricPoint],
    error_logs: Mapping[str, Sequence[LogRecord]],
    blind_at: datetime | None,
    extra_error_logs: Mapping[str, object],
) -> tuple[TimelineEvent, ...]:
    events: list[TimelineEvent] = [
        TimelineEvent(
            ts=d.ts,
            kind="deploy",
            service=d.service,
            title=f"Deploy {d.service} {d.version} ({d.kind})",
            evidence_ids=(d.id, d.commit_sha),
        )
        for d in deploys
    ]
    for p in onsets:
        events.append(
            TimelineEvent(
                ts=p.ts,
                kind="metric_onset",
                service=p.service,
                title=f"{p.service} {p.metric} leaves its baseline (now {p.value:g})",
                evidence_ids=(p.id,),
            )
        )
    for svc, logs in error_logs.items():
        if logs:
            first = logs[0]
            events.append(
                TimelineEvent(
                    ts=first.ts,
                    kind="first_error",
                    service=svc,
                    title=f"First {svc} ERROR: {first.message[:90]}",
                    evidence_ids=(first.id,),
                )
            )
        for r in logs:
            if any(w in r.message.lower() for w in _RESTART_WORDS):
                events.append(
                    TimelineEvent(
                        ts=r.ts, kind="restart", service=svc, title=f"{svc}: {r.message[:90]}", evidence_ids=(r.id,)
                    )
                )
    if blind_at is not None:
        events.append(
            TimelineEvent(
                ts=blind_at,
                kind="telemetry_gap",
                service=service,
                title=f"{service} telemetry stops here; nothing is recorded after this point",
                evidence_ids=_gap_evidence(onsets, extra_error_logs, blind_at),
            )
        )
    events.append(
        TimelineEvent(
            ts=fired_at,
            kind="alert",
            service=service,
            title=f"Alert fired for {service}",
            evidence_ids=(alert_id,),
        )
    )
    return tuple(sorted(events, key=lambda e: (e.ts, _ORDER[e.kind], e.service)))


def _gap_evidence(onsets: Sequence[MetricPoint], seen: Mapping[str, object], at: datetime) -> tuple[str, ...]:
    ids = [i for i, r in seen.items() if getattr(r, "ts", None) == at]
    return tuple(ids)

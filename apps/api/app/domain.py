"""Typed records shared by the generator, the store and the tools.

Every record carries a stable, deterministic `id`. Later phases turn these into
evidence IDs, so an ID must never depend on the wall clock or on insertion order.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Level = Literal["DEBUG", "INFO", "WARN", "ERROR"]
SpanStatus = Literal["ok", "error"]
Source = Literal["logs", "metrics", "traces", "deployments", "commits"]
Severity = Literal["SEV1", "SEV2", "SEV3"]
DeployKind = Literal["code", "config"]


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Service(Frozen):
    name: str
    owner: str
    dependencies: tuple[str, ...] = ()


class LogRecord(Frozen):
    id: str
    service: str
    ts: datetime
    level: Level
    message: str
    trace_id: str | None = None


class MetricPoint(Frozen):
    id: str
    service: str
    metric: str
    ts: datetime
    value: float


class Span(Frozen):
    id: str
    trace_id: str
    service: str
    name: str
    ts: datetime
    duration_ms: float
    status: SpanStatus
    parent_id: str | None = None


class Deployment(Frozen):
    id: str
    service: str
    ts: datetime
    version: str
    commit_sha: str
    kind: DeployKind = "code"


class Commit(Frozen):
    sha: str
    service: str
    ts: datetime
    author: str
    message: str
    files: tuple[str, ...] = ()


class Alert(Frozen):
    id: str
    service: str
    fired_at: datetime
    severity: Severity
    summary: str
    metric: str
    threshold: float


class Coverage(Frozen):
    """Where telemetry was actually collected. No coverage is not the same as no events."""

    service: str
    source: Source
    start: datetime
    end: datetime


class Truth(Frozen):
    """Ground truth for evaluation. Never reachable from a tool."""

    cause_category: str
    summary: str
    culprit: str | None
    inconclusive: bool = False
    key_record_ids: tuple[str, ...] = ()
    misleading_record_ids: tuple[str, ...] = Field(default=())


class Scenario(Frozen):
    number: int
    slug: str
    title: str
    window_start: datetime
    window_end: datetime
    alert: Alert
    services: tuple[Service, ...]
    logs: tuple[LogRecord, ...]
    metrics: tuple[MetricPoint, ...]
    spans: tuple[Span, ...]
    deployments: tuple[Deployment, ...]
    commits: tuple[Commit, ...]
    coverage: tuple[Coverage, ...]
    truth: Truth

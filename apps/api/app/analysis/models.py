from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Confidence = Literal["low", "medium", "high"]
TimelineKind = Literal["deploy", "metric_onset", "first_error", "restart", "telemetry_gap", "alert"]


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class Reason(Frozen):
    text: str
    evidence_ids: tuple[str, ...] = ()


class Finding(Frozen):
    category: str
    culprit: str | None
    summary: str
    confidence: Confidence
    confidence_reason: str
    reasons: tuple[Reason, ...]
    evidence_ids: tuple[str, ...]


class Rejected(Frozen):
    """A candidate cause that was considered and set aside, with the reason."""

    candidate: str
    reason: str
    evidence_ids: tuple[str, ...] = ()


class TimelineEvent(Frozen):
    ts: datetime
    kind: TimelineKind
    service: str
    title: str
    evidence_ids: tuple[str, ...]


class BaselineReport(Frozen):
    finding: Finding
    rejected: tuple[Rejected, ...]
    timeline: tuple[TimelineEvent, ...]
    calls_used: int
    failed_calls: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    records: dict[str, Any] = {}
    blind: bool = False

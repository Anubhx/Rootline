"""Structured shapes the model must return. Kept flat: Gemini's schema support is a subset of JSON Schema."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

CATEGORIES = (
    "bad_deploy",
    "db_pool_exhaustion",
    "dependency_503",
    "memory_leak",
    "queue_backlog",
    "bad_timeout_config",
    "insufficient_evidence",
)


class ToolRequest(BaseModel):
    """A follow-up query. The model names what to look at; code builds the time window."""

    tool: str
    service: str
    metric: str | None = None
    level: str | None = None
    contains: str | None = None
    start_minutes_before_alert: int = Field(default=30, ge=1, le=120)
    end_minutes_before_alert: int = Field(default=0, ge=0, le=119)


class PlanOut(BaseModel):
    rationale: str
    extra_requests: list[ToolRequest] = Field(default_factory=list, max_length=3)


class Hypothesis(BaseModel):
    claim: str
    category: str
    supporting_ids: list[str] = Field(default_factory=list)
    contradicting_ids: list[str] = Field(default_factory=list)
    prediction: str = ""


class HypothesesOut(BaseModel):
    hypotheses: list[Hypothesis] = Field(max_length=3)


class Claim(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class InterpClaim(Claim):
    confidence: Literal["low", "medium", "high"]
    confidence_reason: str


class Action(BaseModel):
    title: str
    kind: Literal["read", "write"]
    risk: str
    rollback_path: str
    evidence_ids: list[str] = Field(default_factory=list)


class ReportOut(BaseModel):
    headline: str
    status: Literal["conclusive", "inconclusive"]
    category: str
    facts: list[Claim] = Field(default_factory=list)
    interpretation: list[InterpClaim] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)

"""The verify node. Code, not a model: a claim stands only if every evidence ID it cites exists."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.agent.schemas import CATEGORIES, Action, Claim, InterpClaim, ReportOut

Confidence = Literal["low", "medium", "high"]


class Decision(BaseModel):
    """What the code concluded. The model may explain this; it may not change it."""

    status: Literal["conclusive", "inconclusive"]
    category: str
    culprit: str | None
    confidence: Confidence
    confidence_reason: str
    source: Literal["rules", "model"]
    disagreement: str | None = None


class Rejection(BaseModel):
    section: str
    text: str
    reason: str


class VerifiedAction(Action):
    requires_approval: bool


class VerifiedReport(BaseModel):
    headline: str
    status: Literal["conclusive", "inconclusive"]
    category: str
    facts: list[Claim]
    interpretation: list[InterpClaim]
    actions: list[VerifiedAction]
    unknowns: list[str]
    rejections: list[Rejection]
    demoted: bool = False


INCONCLUSIVE_HEADLINE = "Inconclusive: the evidence is not enough to name a cause."


def _check(ids: list[str], known: set[str]) -> str | None:
    if not ids:
        return "no_evidence_id"
    bad = [i for i in ids if i not in known]
    return f"unknown_evidence_id: {', '.join(bad)}" if bad else None


def verify_report(report: ReportOut, known: set[str], decision: Decision) -> VerifiedReport:
    rej: list[Rejection] = []
    inconclusive = decision.status == "inconclusive"

    facts: list[Claim] = []
    for c in report.facts:
        why = _check(c.evidence_ids, known)
        (rej.append(Rejection(section="facts", text=c.text, reason=why)) if why else facts.append(c))

    interp: list[InterpClaim] = []
    for c in report.interpretation:
        if inconclusive:
            rej.append(
                Rejection(section="interpretation", text=c.text, reason="inconclusive: no cause may be asserted")
            )
            continue
        why = _check(c.evidence_ids, known)
        (rej.append(Rejection(section="interpretation", text=c.text, reason=why)) if why else interp.append(c))

    actions: list[VerifiedAction] = []
    for a in report.actions:
        if inconclusive and a.kind == "write":
            rej.append(
                Rejection(
                    section="actions",
                    text=a.title,
                    reason="inconclusive: write actions are not allowed without a cause",
                )
            )
            continue
        why = _check(a.evidence_ids, known)
        if why:
            rej.append(Rejection(section="actions", text=a.title, reason=why))
            continue
        actions.append(VerifiedAction(**a.model_dump(), requires_approval=a.kind == "write"))

    if report.category != decision.category or report.category not in CATEGORIES:
        rej.append(Rejection(section="category", text=report.category, reason="category_mismatch"))

    status = decision.status
    demoted = False
    if status == "conclusive" and not interp:
        status, demoted = "inconclusive", True
        rej.append(Rejection(section="status", text="conclusive", reason="no_supported_interpretation"))

    return VerifiedReport(
        headline=INCONCLUSIVE_HEADLINE if status == "inconclusive" else report.headline,
        status=status,
        category=decision.category if not demoted else "insufficient_evidence",
        facts=facts,
        interpretation=interp,
        actions=actions,
        unknowns=report.unknowns,
        rejections=rej,
        demoted=demoted,
    )

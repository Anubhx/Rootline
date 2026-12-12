from __future__ import annotations

from app.agent.schemas import Action, Claim, InterpClaim, ReportOut
from app.agent.verify import Decision, verify_report

KNOWN = {"log:a:1", "met:a:x:1", "dep:a:v1"}


def decision(status="conclusive", category="bad_deploy") -> Decision:
    return Decision(
        status=status,
        category=category,
        culprit="dep:a:v1",
        confidence="high",
        confidence_reason="r",
        source="rules",
        disagreement=None,
    )


def report(**kw) -> ReportOut:
    base = dict(
        headline="h",
        status="conclusive",
        category="bad_deploy",
        facts=[Claim(text="f1", evidence_ids=["log:a:1"])],
        interpretation=[
            InterpClaim(text="i1", evidence_ids=["dep:a:v1", "log:a:1"], confidence="high", confidence_reason="why")
        ],
        actions=[Action(title="roll back", kind="write", risk="r", rollback_path="p", evidence_ids=["dep:a:v1"])],
        unknowns=["u"],
    )
    base.update(kw)
    return ReportOut(**base)


def test_a_clean_report_passes_untouched() -> None:
    v = verify_report(report(), KNOWN, decision())
    assert v.rejections == [] and v.status == "conclusive"
    assert len(v.facts) == len(v.interpretation) == len(v.actions) == 1


def test_a_claim_with_an_unknown_id_is_rejected_whole() -> None:
    r = report(
        facts=[
            Claim(text="ok", evidence_ids=["log:a:1"]),
            Claim(text="invented", evidence_ids=["log:a:1", "log:a:99999"]),
        ]
    )
    v = verify_report(r, KNOWN, decision())
    assert [c.text for c in v.facts] == ["ok"]
    assert v.rejections[0].reason.startswith("unknown_evidence_id") and "log:a:99999" in v.rejections[0].reason


def test_a_claim_without_any_id_is_rejected() -> None:
    v = verify_report(report(facts=[Claim(text="vibes", evidence_ids=[])]), KNOWN, decision())
    assert v.facts == [] and v.rejections[0].reason == "no_evidence_id"


def test_unknown_ids_in_actions_and_interpretation_are_rejected_too() -> None:
    r = report(
        interpretation=[InterpClaim(text="x", evidence_ids=["nope"], confidence="low", confidence_reason="r")],
        actions=[Action(title="a", kind="read", risk="r", rollback_path="n/a", evidence_ids=["nope"])],
    )
    v = verify_report(r, KNOWN, decision())
    assert v.interpretation == [] and v.actions == []
    assert {x.section for x in v.rejections} == {"interpretation", "actions", "status"}  # status: demoted


def test_an_inconclusive_decision_forbids_cause_claims_and_write_actions() -> None:
    d = decision(status="inconclusive", category="insufficient_evidence")
    r = report(
        actions=[
            Action(title="roll back", kind="write", risk="r", rollback_path="p", evidence_ids=["dep:a:v1"]),
            Action(title="restore telemetry", kind="read", risk="none", rollback_path="n/a", evidence_ids=["log:a:1"]),
        ]
    )
    v = verify_report(r, KNOWN, d)
    assert v.status == "inconclusive" and v.category == "insufficient_evidence"
    assert v.interpretation == []
    assert [a.title for a in v.actions] == ["restore telemetry"]
    assert "inconclusive" in v.headline.lower()
    assert any(x.reason.startswith("inconclusive") for x in v.rejections)


def test_the_model_cannot_change_the_decided_category() -> None:
    v = verify_report(report(category="memory_leak"), KNOWN, decision())
    assert v.category == "bad_deploy"
    assert any(x.reason == "category_mismatch" for x in v.rejections)


def test_a_conclusive_report_left_with_no_interpretation_is_demoted() -> None:
    r = report(interpretation=[InterpClaim(text="x", evidence_ids=["nope"], confidence="low", confidence_reason="r")])
    v = verify_report(r, KNOWN, decision())
    assert v.status == "inconclusive" and v.demoted


def test_write_actions_are_marked_as_needing_approval() -> None:
    v = verify_report(report(), KNOWN, decision())
    assert v.actions[0].requires_approval is True

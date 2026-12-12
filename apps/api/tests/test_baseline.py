from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from app.analysis.baseline import IncidentContext, run_baseline
from app.analysis.onset import detect_onset
from app.domain import MetricPoint
from app.scenarios import SCENARIO_SLUGS, generate
from app.scenarios.builder import at
from app.store import InMemoryStore
from app.tools.gateway import ToolGateway


def ctx(slug: str) -> tuple[IncidentContext, Any]:
    s = generate(slug)
    c = IncidentContext(service=s.alert.service, fired_at=s.alert.fired_at, alert_id=s.alert.id)
    return c, s


def run(slug: str):
    c, s = ctx(slug)
    gw = ToolGateway(InMemoryStore(s))
    return run_baseline(gw, c), s, gw


# ---- onset detection ---------------------------------------------------------------
def pts(values: list[float]) -> list[MetricPoint]:
    return [MetricPoint(id=f"m{i}", service="s", metric="x", ts=at(i), value=v) for i, v in enumerate(values)]


def test_onset_needs_a_sustained_shift() -> None:
    flat = [10.0, 10.2, 9.9] * 20
    assert detect_onset(pts(flat)) is None
    one_spike = flat[:40] + [99.0] + flat[41:]
    assert detect_onset(pts(one_spike)) is None


def test_onset_returns_the_first_point_of_the_shift() -> None:
    values = [10.0, 10.2, 9.9] * 20
    values[40:] = [30.0] * (len(values) - 40)
    assert detect_onset(pts(values)).id == "m40"  # type: ignore[union-attr]


def test_onset_is_none_when_there_is_not_enough_history() -> None:
    assert detect_onset(pts([1.0, 2.0, 50.0])) is None


# ---- the gate: scenario 1 timeline is correct --------------------------------------
def test_scenario_1_timeline_is_correct() -> None:
    report, s, _ = run("bad_deploy")
    kinds = [(e.kind, e.service) for e in report.timeline]
    deploy = next(e for e in report.timeline if e.kind == "deploy")
    onset = next(e for e in report.timeline if e.kind == "metric_onset" and "error_rate" in e.title)
    first_err = next(e for e in report.timeline if e.kind == "first_error")
    alert = next(e for e in report.timeline if e.kind == "alert")

    assert deploy.ts == at(52) and deploy.service == "checkout"
    assert "v2.14.0" in deploy.title
    assert onset.ts == at(53) and onset.service == "checkout"
    assert first_err.service == "checkout" and at(53) <= first_err.ts < at(54)
    assert "TypeError" in first_err.title
    assert alert.ts == at(60)
    # Order is the whole point: change, then onset, then error, then page.
    assert deploy.ts < onset.ts <= first_err.ts < alert.ts
    assert [e.ts for e in report.timeline] == sorted(e.ts for e in report.timeline)
    # Healthy neighbours contribute nothing to the story.
    assert ("metric_onset", "payments") not in kinds
    assert ("first_error", "payments") not in kinds


def test_timeline_cites_only_records_the_tools_returned() -> None:
    for slug in SCENARIO_SLUGS:
        report, _, _ = run(slug)
        for e in report.timeline:
            assert e.evidence_ids, (slug, e.title)
            for rid in e.evidence_ids:
                assert rid in report.evidence_ids, (slug, rid)
        for rid in report.finding.evidence_ids:
            assert rid in report.evidence_ids


# ---- classification (regression on the development scenarios) ---------------------------
@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_baseline_names_the_documented_cause(slug: str) -> None:
    report, s, _ = run(slug)
    assert report.finding.category == s.truth.cause_category
    assert (report.finding.category == "insufficient_evidence") == s.truth.inconclusive
    if s.truth.culprit:
        assert report.finding.culprit == s.truth.culprit


@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_baseline_cites_the_key_evidence(slug: str) -> None:
    report, s, _ = run(slug)
    if s.truth.inconclusive:
        return

    # Citing the right series at a neighbouring minute is correct; only the series matters.
    def family(rid: str) -> str:
        return rid.rsplit(":", 1)[0] if rid.startswith("met:") else rid

    cited = {family(i) for i in report.finding.evidence_ids}
    assert cited & {family(i) for i in s.truth.key_record_ids}, "finding cites none of the key records"


# ---- hard rules ----------------------------------------------------------------------
@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_baseline_stays_inside_the_tool_budget(slug: str) -> None:
    report, _, gw = run(slug)
    assert report.calls_used == len(gw.audit) <= 20


def test_a_deploy_before_the_failure_is_not_proof() -> None:
    report, s, _ = run("misleading_deploy")
    deploy = s.deployments[0]
    assert report.finding.category == "dependency_503"
    assert deploy.id not in report.finding.evidence_ids
    rejected = {r.candidate: r for r in report.rejected}
    assert deploy.id in rejected
    assert "payments" in rejected[deploy.id].reason
    # The deploy still appears on the timeline: it happened, it just did not cause this.
    assert any(e.kind == "deploy" for e in report.timeline)


def test_missing_telemetry_is_inconclusive_and_says_why() -> None:
    report, _, _ = run("missing_telemetry")
    f = report.finding
    assert f.category == "insufficient_evidence" and f.culprit is None
    assert f.confidence == "low"
    assert any("telemetry" in r.text.lower() for r in f.reasons)
    assert any(e.kind == "telemetry_gap" for e in report.timeline)
    # The tempting deploy is listed as not enough, never as the cause.
    assert any("deploy" in r.candidate or r.candidate.startswith("dep:") for r in report.rejected)


class FailingLogsStore(InMemoryStore):
    def logs(self, *a: Any, **k: Any):  # type: ignore[no-untyped-def]
        raise RuntimeError("log backend down")


def test_a_failed_tool_is_never_read_as_no_issue_found() -> None:
    s = generate("bad_deploy")
    gw = ToolGateway(FailingLogsStore(s))
    report = run_baseline(gw, IncidentContext(service="checkout", fired_at=s.alert.fired_at, alert_id=s.alert.id))
    assert report.finding.category == "insufficient_evidence"
    assert any(c.startswith("get_logs") for c in report.failed_calls)
    assert any("failed" in r.text.lower() for r in report.finding.reasons)


def test_confidence_is_a_band_with_a_reason() -> None:
    for slug in SCENARIO_SLUGS:
        f = run(slug)[0].finding
        assert f.confidence in {"low", "medium", "high"}
        assert f.confidence_reason.strip()


def test_baseline_is_deterministic() -> None:
    a = run("db_pool_exhaustion")[0].model_dump_json()
    b = run("db_pool_exhaustion")[0].model_dump_json()
    assert a == b


def test_the_context_window_is_one_hour_before_the_alert() -> None:
    c, s = ctx("bad_deploy")
    assert c.window_start == s.alert.fired_at - timedelta(hours=1) == s.window_start


def test_memory_growth_is_tied_to_the_deploy_that_preceded_it() -> None:
    report, s, _ = run("memory_leak")
    deploy = s.deployments[0]
    mem_onset = next(e for e in report.timeline if "memory_mb" in e.title)
    assert deploy.ts < mem_onset.ts <= deploy.ts + timedelta(minutes=10)
    assert deploy.id in report.finding.evidence_ids
    assert any("not proven" in r.text for r in report.finding.reasons)

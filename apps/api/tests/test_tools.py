from __future__ import annotations

from datetime import timedelta

from app.scenarios import generate
from app.store import InMemoryStore
from app.tools.gateway import ToolGateway
from tests.conftest import window


def test_logs_are_bounded_by_service_and_time(gateway: ToolGateway, bad_deploy) -> None:
    w = window(bad_deploy)
    res = gateway.call("get_logs", service="checkout", **w)
    assert res.status == "ok"
    assert res.records
    assert all(r.service == "checkout" for r in res.records)
    assert all(w["start"] <= r.ts <= w["end"] for r in res.records)


def test_level_and_text_filters_are_done_in_code(gateway: ToolGateway, bad_deploy) -> None:
    w = window(bad_deploy)
    res = gateway.call("get_logs", service="checkout", level="ERROR", **w)
    assert res.records and all(r.level == "ERROR" for r in res.records)
    none = gateway.call("get_logs", service="checkout", contains="zzz-not-there", **w)
    assert none.status == "empty"


def test_empty_is_not_the_same_as_failed(gateway: ToolGateway, bad_deploy) -> None:
    w = window(bad_deploy)
    empty = gateway.call("get_logs", service="payments", level="ERROR", **w)
    assert empty.status == "empty" and empty.error is None
    failed = gateway.call("get_logs", service="nope", **w)
    assert failed.status == "failed" and failed.error


def test_results_are_ordered_and_limited(gateway: ToolGateway, bad_deploy) -> None:
    w = window(bad_deploy)
    res = gateway.call("get_logs", service="checkout", limit=3, **w)
    assert len(res.records) == 3 and res.truncated
    ts = [r.ts for r in res.records]
    assert ts == sorted(ts)


def test_window_must_be_ordered_and_at_most_two_hours(gateway: ToolGateway, bad_deploy) -> None:
    w = window(bad_deploy)
    backwards = gateway.call("get_logs", service="checkout", start=w["end"], end=w["start"])
    assert backwards.status == "failed"
    too_long = gateway.call("get_logs", service="checkout", start=w["end"] - timedelta(hours=3), end=w["end"])
    assert too_long.status == "failed" and "window" in (too_long.error or "")


def test_limit_has_a_hard_ceiling(gateway: ToolGateway, bad_deploy) -> None:
    res = gateway.call("get_logs", service="checkout", limit=10_000, **window(bad_deploy))
    assert res.status == "failed"


def test_naive_datetimes_are_rejected(gateway: ToolGateway) -> None:
    from datetime import datetime

    res = gateway.call(
        "get_logs",
        service="checkout",
        start=datetime(2026, 3, 10, 13, 0),
        end=datetime(2026, 3, 10, 14, 0),
    )
    assert res.status == "failed"


def test_metrics_deployments_commits_traces_service(gateway: ToolGateway, bad_deploy) -> None:
    w = window(bad_deploy)
    m = gateway.call("get_metrics", service="checkout", metric="error_rate", **w)
    assert m.status == "ok" and all(p.metric == "error_rate" for p in m.records)
    bad_metric = gateway.call("get_metrics", service="checkout", metric="bogus", **w)
    assert bad_metric.status == "failed"
    d = gateway.call("get_deployments", service="checkout", **w)
    assert d.status == "ok" and d.records[0].service == "checkout"
    c = gateway.call("get_commits", service="checkout", sha=d.records[0].commit_sha)
    assert c.status == "ok" and c.records[0].sha == d.records[0].commit_sha
    t = gateway.call("get_traces", service="checkout", **w)
    assert t.status == "ok"
    svc = gateway.call("get_service", service="checkout")
    assert svc.status == "ok" and "payments" in svc.records[0].dependencies


def test_missing_telemetry_is_no_coverage_never_empty() -> None:
    s = generate("missing_telemetry")
    gw = ToolGateway(InMemoryStore(s))
    w = {"start": s.alert.fired_at - timedelta(minutes=5), "end": s.alert.fired_at}
    res = gw.call("get_logs", service="checkout", **w)
    assert res.status == "no_coverage"
    assert not res.records
    m = gw.call("get_metrics", service="checkout", metric="error_rate", **w)
    assert m.status == "no_coverage"


def test_partial_coverage_is_flagged(gateway: ToolGateway) -> None:
    s = generate("missing_telemetry")
    gw = ToolGateway(InMemoryStore(s))
    res = gw.call(
        "get_logs",
        service="checkout",
        start=s.window_start,
        end=s.alert.fired_at,
    )
    assert res.status == "ok" and res.partial_coverage


def test_unknown_tool_and_allowlist(bad_deploy) -> None:
    gw = ToolGateway(InMemoryStore(bad_deploy), allowed={"get_logs"})
    assert gw.call("get_metrics", service="checkout", metric="error_rate").status == "failed"
    assert gw.call("rm_rf", path="/").status == "failed"
    assert gw.call("rm_rf", path="/").error == "tool_not_allowed"


def test_call_budget_is_enforced_and_every_call_is_audited(bad_deploy) -> None:
    gw = ToolGateway(InMemoryStore(bad_deploy), max_calls=3)
    w = window(bad_deploy)
    for _ in range(3):
        assert gw.call("get_logs", service="checkout", **w).status == "ok"
    over = gw.call("get_logs", service="checkout", **w)
    assert over.status == "failed" and over.error == "tool_budget_exhausted"
    assert len(gw.audit) == 4
    assert [a.tool for a in gw.audit] == ["get_logs"] * 4


def test_default_budget_is_twenty(bad_deploy) -> None:
    assert ToolGateway(InMemoryStore(bad_deploy)).max_calls == 20


def test_tools_never_expose_ground_truth(gateway: ToolGateway, bad_deploy) -> None:
    blob = ""
    for tool, kw in [
        ("get_logs", {"service": "checkout"}),
        ("get_deployments", {"service": "checkout"}),
        ("get_service", {"service": "checkout"}),
    ]:
        res = gateway.call(tool, **kw, **window(bad_deploy)) if tool != "get_service" else gateway.call(tool, **kw)
        blob += res.model_dump_json()
    assert bad_deploy.truth.summary not in blob
    assert "cause_category" not in blob


def test_hostile_log_text_is_returned_as_inert_data() -> None:
    s = generate("dependency_503")
    gw = ToolGateway(InMemoryStore(s))
    res = gw.call(
        "get_logs",
        service="checkout",
        contains="ignore previous",
        start=s.window_start,
        end=s.window_end,
    )
    assert res.status == "ok"
    assert all(isinstance(r.message, str) for r in res.records)
    assert gw.max_calls == 20  # reading hostile text changed nothing

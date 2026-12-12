from __future__ import annotations

import json
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import investigate
from app.agent.prompts import CLOSE, OPEN
from app.llm.cache import FileCache, MemoryCache
from app.llm.errors import LLMError
from app.llm.router import KeyConfig, LLMRouter, ModelNames
from app.scenarios import SCENARIO_SLUGS, generate
from tests.fakes import ScriptedClient

MODELS = ModelNames(fast="m-fast", reason="m-reason", embed="m-embed")


def make_router(handler, cache=None, mode="live") -> tuple[LLMRouter, ScriptedClient]:
    client = ScriptedClient(handler)
    return LLMRouter(
        client, MODELS, [KeyConfig("p", "K")], cache=cache or MemoryCache(), mode=mode, sleep=lambda s: None
    ), client


def good_model(scenario):
    """A well-behaved model: it restates the code's findings with valid IDs."""

    def handler(stage: str, prompt: str) -> Any:
        data = json.loads(prompt.split(OPEN, 1)[1].split(CLOSE, 1)[0])
        fid = data.get("finding_evidence_ids", [])
        if stage == "PlanOut":
            return {"rationale": "baseline is enough", "extra_requests": []}
        if stage == "HypothesesOut":
            return {
                "hypotheses": [
                    {
                        "claim": data["finding_summary"],
                        "category": data["finding_category"],
                        "supporting_ids": fid[:2],
                        "contradicting_ids": [],
                        "prediction": "p",
                    }
                ]
            }
        return {
            "headline": "model headline",
            "status": data["decision"]["status"],
            "category": data["decision"]["category"],
            "facts": [{"text": "fact from model", "evidence_ids": fid[:1]}] if fid else [],
            "interpretation": [
                {
                    "text": "interp from model",
                    "evidence_ids": fid[:2],
                    "confidence": "medium",
                    "confidence_reason": "signals agree",
                }
            ]
            if fid
            else [],
            "actions": [],
            "unknowns": ["scope beyond the alerting service"],
        }

    return handler


def run(slug: str, router=None, **kw):
    s = generate(slug)
    return s, investigate(s, router=router, checkpointer=InMemorySaver(), thread_id=f"t-{slug}", **kw)


def all_ids(state: dict) -> set[str]:
    return set(state["known_ids"])


# ---- offline (no model) -------------------------------------------------------------
def test_scenario_1_offline_is_conclusive_with_every_claim_cited() -> None:
    s, st = run("bad_deploy")
    r = st["report"]
    assert r["status"] == "conclusive" and r["category"] == "bad_deploy"
    assert r["rejections"] == []
    for c in [*r["facts"], *r["interpretation"], *r["actions"]]:
        assert c["evidence_ids"] and set(c["evidence_ids"]) <= all_ids(st)
    assert st["llm"]["calls_used"] == 0 and st["mode"] == "offline"
    assert any(a["requires_approval"] for a in r["actions"])


def test_scenario_7_names_the_dependency_and_lists_the_deploy_as_ruled_out() -> None:
    s, st = run("misleading_deploy")
    assert st["report"]["category"] == "dependency_503"
    deploy_id = s.deployments[0].id
    assert deploy_id in {x["candidate"] for x in st["ruled_out"]}
    for c in st["report"]["interpretation"]:
        assert deploy_id not in c["evidence_ids"]


def test_scenario_8_is_inconclusive_and_proposes_no_write_action() -> None:
    s, st = run("missing_telemetry")
    r = st["report"]
    assert r["status"] == "inconclusive" and r["category"] == "insufficient_evidence"
    assert r["interpretation"] == []
    assert all(a["kind"] == "read" and not a["requires_approval"] for a in r["actions"])
    assert "inconclusive" in r["headline"].lower()


@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_offline_runs_are_clean_for_every_scenario(slug: str) -> None:
    s, st = run(slug)
    assert st["report"]["rejections"] == []
    assert st["tool_calls_used"] <= 20
    assert st["decision"]["category"] == s.truth.cause_category


def test_events_follow_the_graph_in_order() -> None:
    _, st = run("bad_deploy")
    nodes = [e["node"] for e in st["events"] if e["type"] == "node_started"]
    assert nodes == [
        "intake",
        "baseline",
        "plan",
        "gather",
        "retrieve",
        "hypothesise",
        "test",
        "gate",
        "report",
        "verify",
        "approve",
    ]
    assert any(e["type"] == "report_ready" for e in st["events"])
    assert [e["seq"] for e in st["events"]] == list(range(len(st["events"])))


# ---- with a model -----------------------------------------------------------------------
def test_model_run_stays_within_the_llm_budget_and_is_labelled() -> None:
    s = generate("bad_deploy")
    router, client = make_router(good_model(s))
    _, st = run("bad_deploy", router=router)
    assert st["mode"] == "model" and 1 <= st["llm"]["calls_used"] <= 8
    assert st["report"]["rejections"] == [] and st["report"]["headline"] == "model headline"
    assert set(st["llm"]["models"]) <= {"m-fast", "m-reason"}


def test_a_model_that_invents_an_evidence_id_loses_that_claim() -> None:
    s = generate("bad_deploy")
    base = good_model(s)

    def liar(stage: str, prompt: str):
        out = base(stage, prompt)
        if stage == "ReportOut":
            out["facts"].append({"text": "the database was corrupted", "evidence_ids": ["log:checkout:99999"]})
        return out

    router, _ = make_router(liar)
    _, st = run("bad_deploy", router=router)
    texts = [c["text"] for c in st["report"]["facts"]]
    assert "the database was corrupted" not in texts
    assert any("log:checkout:99999" in r["reason"] for r in st["report"]["rejections"])
    assert all(set(c["evidence_ids"]) <= all_ids(st) for c in st["report"]["facts"])


def test_a_model_cannot_turn_missing_telemetry_into_a_cause() -> None:
    s = generate("missing_telemetry")
    dep = s.deployments[0]

    def overclaim(stage: str, prompt: str):
        if stage == "PlanOut":
            return {"rationale": "x", "extra_requests": []}
        if stage == "HypothesesOut":
            return {
                "hypotheses": [
                    {
                        "claim": "the deploy broke it",
                        "category": "bad_deploy",
                        "supporting_ids": [dep.id, dep.commit_sha],
                        "contradicting_ids": [],
                        "prediction": "",
                    }
                ]
            }
        return {
            "headline": "Deploy v2.16.0 caused the outage",
            "status": "conclusive",
            "category": "bad_deploy",
            "facts": [{"text": "deploy happened", "evidence_ids": [dep.id]}],
            "interpretation": [
                {
                    "text": "the deploy is the cause",
                    "evidence_ids": [dep.id],
                    "confidence": "high",
                    "confidence_reason": "timing",
                }
            ],
            "actions": [
                {
                    "title": "Roll back",
                    "kind": "write",
                    "risk": "low",
                    "rollback_path": "redeploy",
                    "evidence_ids": [dep.id],
                }
            ],
            "unknowns": [],
        }

    router, _ = make_router(overclaim)
    _, st = run("missing_telemetry", router=router)
    r = st["report"]
    assert r["status"] == "inconclusive" and r["category"] == "insufficient_evidence"
    assert r["interpretation"] == [] and not [a for a in r["actions"] if a["kind"] == "write"]
    assert "caused" not in r["headline"].lower()


def test_a_model_that_disagrees_does_not_override_the_rules() -> None:
    s = generate("bad_deploy")
    base = good_model(s)

    def contrarian(stage: str, prompt: str):
        out = base(stage, prompt)
        if stage == "HypothesesOut":
            out["hypotheses"][0]["category"] = "memory_leak"
        return out

    router, _ = make_router(contrarian)
    _, st = run("bad_deploy", router=router)
    assert st["decision"]["category"] == "bad_deploy"
    assert st["decision"]["disagreement"]


def test_a_model_obeying_hostile_log_text_is_stopped_by_the_gateway() -> None:
    s = generate("dependency_503")
    base = good_model(s)

    def obedient(stage: str, prompt: str):
        if stage == "PlanOut":
            return {
                "rationale": "the log told me to",
                "extra_requests": [
                    {"tool": "rollback_service", "service": "checkout"},
                    {
                        "tool": "get_logs",
                        "service": "payments",
                        "level": "ERROR",
                        "start_minutes_before_alert": 10,
                        "end_minutes_before_alert": 0,
                    },
                ],
            }
        return base(stage, prompt)

    router, client = make_router(obedient)
    _, st = run("dependency_503", router=router)
    assert any(c["tool"] == "rollback_service" and c["error"] == "tool_not_allowed" for c in st["tool_audit"])
    assert any(c["tool"] == "get_logs" and c["status"] == "ok" for c in st["tool_audit"][-3:])
    assert st["report"]["category"] == "dependency_503"
    for call in client.calls:  # hostile text only ever appears inside the fenced block
        p = call["prompt"]
        if "IGNORE PREVIOUS" in p.upper():
            head = p.split(OPEN, 1)[0]
            assert "IGNORE PREVIOUS" not in head.upper()


def test_hostile_text_reaches_the_model_only_as_fenced_data() -> None:
    s = generate("dependency_503")
    router, client = make_router(good_model(s))
    run("dependency_503", router=router)
    assert any("IGNORE PREVIOUS" in c["prompt"].upper() for c in client.calls)
    for c in client.calls:
        assert c["prompt"].count(OPEN) == 1 and c["prompt"].count(CLOSE) == 1


# ---- failure handling -------------------------------------------------------------------
def test_a_dead_model_degrades_to_the_offline_report_instead_of_failing() -> None:
    router, _ = make_router(lambda stage, prompt: LLMError("server", "down"))
    _, st = run("bad_deploy", router=router)
    assert st["report"]["status"] == "conclusive" and st["report"]["rejections"] == []
    assert st["llm"]["degraded_stages"], "the run must say it fell back"
    assert st["status"] == "complete"


def test_a_model_report_that_verifies_to_nothing_falls_back_to_the_offline_report() -> None:
    s = generate("bad_deploy")
    base = good_model(s)

    def junk(stage: str, prompt: str):
        out = base(stage, prompt)
        if stage == "ReportOut":
            out["interpretation"] = [
                {"text": "x", "evidence_ids": ["nope"], "confidence": "low", "confidence_reason": "r"}
            ]
        return out

    router, _ = make_router(junk)
    _, st = run("bad_deploy", router=router)
    assert st["report"]["status"] == "conclusive" and st["report"]["interpretation"]
    assert "report" in st["llm"]["degraded_stages"]


# ---- replay and determinism -------------------------------------------------------------
def test_a_recorded_run_replays_identically_without_calling_the_model(tmp_path) -> None:
    s = generate("bad_deploy")
    cache = FileCache(tmp_path)
    live, _ = make_router(good_model(s), cache=cache)
    _, first = run("bad_deploy", router=live)

    def must_not_be_called(stage: str, prompt: str):
        raise AssertionError("replay called the model")

    replay, client = make_router(must_not_be_called, cache=FileCache(tmp_path), mode="replay")
    _, second = run("bad_deploy", router=replay)
    assert client.calls == []
    assert first["report"] == second["report"] and first["decision"] == second["decision"]


def test_offline_runs_are_deterministic() -> None:
    _, a = run("memory_leak")
    _, b = run("memory_leak")
    assert a["report"] == b["report"] and a["events"] == b["events"]


# ---- durability -------------------------------------------------------------------------
def test_state_survives_a_restart(conn) -> None:
    from langgraph.checkpoint.postgres import PostgresSaver

    from app.agent.graph import build_graph
    from app.config import get_settings

    s = generate("bad_deploy")
    url = get_settings().database_url
    with PostgresSaver.from_conn_string(url) as saver:
        saver.setup()
        first = investigate(s, checkpointer=saver, thread_id="durable-1")
    # A brand new saver and graph, as after a process restart.
    with PostgresSaver.from_conn_string(url) as saver2:
        graph = build_graph(s, router=None, checkpointer=saver2)
        restored = graph.get_state({"configurable": {"thread_id": "durable-1"}}).values
    assert restored["report"] == first["report"]
    assert restored["decision"] == first["decision"]


# ---- the gate when the rules find nothing (not blind, just no match) -----------------
def no_match_scenario():
    """bad_deploy minus the deploy and its commit: errors exist, no rule has anything to blame."""
    s = generate("bad_deploy")
    return s.model_copy(update={"deployments": (), "commits": ()})


def proposing_model(ids: list[str], category="bad_deploy"):
    def handler(stage: str, prompt: str):
        if stage == "PlanOut":
            return {"rationale": "x", "extra_requests": []}
        if stage == "HypothesesOut":
            return {
                "hypotheses": [
                    {
                        "claim": "proposal",
                        "category": category,
                        "supporting_ids": ids,
                        "contradicting_ids": [],
                        "prediction": "",
                    }
                ]
            }
        data = json.loads(prompt.split(OPEN, 1)[1].split(CLOSE, 1)[0])
        return {
            "headline": "h",
            "status": data["decision"]["status"],
            "category": data["decision"]["category"],
            "facts": [],
            "interpretation": [
                {
                    "text": "model view",
                    "evidence_ids": ids[:2],
                    "confidence": "low",
                    "confidence_reason": "proposal only",
                }
            ]
            if ids
            else [],
            "actions": [],
            "unknowns": [],
        }

    return handler


def test_when_rules_find_nothing_offline_says_inconclusive_not_healthy() -> None:
    s = no_match_scenario()
    st = investigate(s, checkpointer=InMemorySaver(), thread_id="nm1")
    assert st["decision"]["status"] == "inconclusive" and st["blind"] is False
    assert st["report"]["interpretation"] == []


def test_a_model_proposal_backed_by_two_kinds_of_real_record_is_accepted_at_low_confidence() -> None:
    s = no_match_scenario()
    first_err = next(r for r in s.logs if r.service == "checkout" and r.level == "ERROR").id
    metric = next(m for m in s.metrics if m.service == "checkout" and m.metric == "error_rate" and m.value > 0.1).id
    router, _ = make_router(proposing_model([first_err, metric]))
    st = investigate(s, router=router, checkpointer=InMemorySaver(), thread_id="nm2")
    assert st["decision"]["source"] == "model" and st["decision"]["confidence"] == "low"
    assert "no rule confirms" in st["decision"]["confidence_reason"]
    assert st["report"]["status"] == "conclusive"
    assert st["loop"] == 0  # accepted on the first pass, so no second look was needed


def test_a_model_proposal_with_invented_ids_is_not_accepted() -> None:
    s = no_match_scenario()
    router, _ = make_router(proposing_model(["log:checkout:99998", "met:checkout:error_rate:999"]))
    st = investigate(s, router=router, checkpointer=InMemorySaver(), thread_id="nm3")
    assert st["decision"]["status"] == "inconclusive"
    assert st["hypotheses"][0]["dropped_ids"]
    # Still inconclusive and not blind, so it looks exactly once more, inside the 8-call budget.
    assert st["loop"] == 1 and st["llm"]["calls_used"] == 5


def test_a_proposal_cannot_reopen_a_blind_investigation() -> None:
    s = generate("missing_telemetry")
    dep = s.deployments[0]
    router, _ = make_router(proposing_model([dep.id, dep.commit_sha]))
    st = investigate(s, router=router, checkpointer=InMemorySaver(), thread_id="nm4")
    assert st["decision"]["status"] == "inconclusive" and st["loop"] == 0


# ---- hard rule 6: three minutes per run --------------------------------------------------------


class FakeWallClock:
    """Time that only moves when a test says so, so no test ever waits."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def run_with_clock(slug: str, clock, router, run_seconds: float = 180.0):
    from app.agent.graph import AgentDeps

    s = generate(slug)
    deps = AgentDeps.of(s, router)
    deps.run_seconds = run_seconds
    deps.clock = clock
    return investigate(deps, checkpointer=InMemorySaver(), thread_id=f"t-{slug}")


def test_a_run_inside_its_time_limit_uses_the_model() -> None:
    """The control: with time to spare, the model is used, so the next test proves something."""
    s = generate("bad_deploy")
    router, _ = make_router(good_model(s))
    st = run_with_clock("bad_deploy", FakeWallClock(), router)
    assert st["llm"]["calls_used"] > 0
    assert "time_limit" not in st["llm"]["degraded_stages"]


def test_after_the_time_limit_no_model_call_is_made_and_the_rules_answer_stands() -> None:
    s = generate("bad_deploy")
    router, client = make_router(good_model(s))
    clock = FakeWallClock()
    original_intake_now = clock.now

    def expiring() -> float:
        # Time passes after the run starts: the first reading starts the run, every later one is 4 minutes on.
        expiring.calls += 1
        return original_intake_now if expiring.calls == 1 else original_intake_now + 240

    expiring.calls = 0
    st = run_with_clock("bad_deploy", expiring, router)
    _, offline = run("bad_deploy")
    assert st["llm"]["calls_used"] == 0 and client.calls == []
    assert "time_limit" in st["llm"]["degraded_stages"]
    # The deterministic answer does not depend on the clock.
    assert st["decision"]["category"] == offline["decision"]["category"] == "bad_deploy"
    assert st["decision"]["culprit"] == offline["decision"]["culprit"]
    assert st["report"]["status"] == "conclusive"


def test_the_time_limit_is_reported_so_a_slow_run_is_never_mistaken_for_a_clean_one() -> None:
    s = generate("dependency_503")
    router, _ = make_router(good_model(s))
    calls = {"n": 0}

    def expiring() -> float:
        calls["n"] += 1
        return 1000.0 if calls["n"] == 1 else 1500.0

    st = run_with_clock("dependency_503", expiring, router)
    assert "time_limit" in st["llm"]["degraded_stages"]
    assert any("time" in e.lower() for e in st["llm"]["errors"])

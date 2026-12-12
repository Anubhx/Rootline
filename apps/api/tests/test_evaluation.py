from __future__ import annotations

import copy
import json
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import investigate
from app.evaluation import evaluate, score, summarise
from app.rag.search import MemoryRetriever
from app.scenarios import SCENARIO_SLUGS, generate
from app.scenarios.heldout import HELDOUT_SLUGS, generate_heldout

APPS = Path(__file__).resolve().parents[2]
REPO = APPS.parent


def _state(slug: str):
    s = generate(slug)
    return s, investigate(s, retriever=MemoryRetriever(), checkpointer=InMemorySaver(), thread_id=f"t-{slug}")


def test_a_correct_run_scores_correct() -> None:
    s, st = _state("bad_deploy")
    r = score(s, st)
    assert r["category_correct"] and r["culprit_correct"] and not r["wrong_and_conclusive"]


def test_the_scorer_can_say_no() -> None:
    """An evaluator that always says 'correct' is worthless, so prove it can fail a run."""
    s, st = _state("bad_deploy")
    wrong = copy.deepcopy(st)
    wrong["decision"]["category"] = "memory_leak"
    wrong["decision"]["culprit"] = "checkout:memory"
    r = score(s, wrong)
    assert not r["category_correct"] and not r["culprit_correct"]
    assert r["wrong_and_conclusive"]


def test_blaming_the_decoy_is_counted() -> None:
    s, st = _state("misleading_deploy")
    assert score(s, st)["decoy_blamed"] is False
    bad = copy.deepcopy(st)
    bad["decision"]["culprit"] = "dep:checkout:v2.15.1"
    assert score(s, bad)["decoy_blamed"] is True


def test_an_inconclusive_truth_requires_an_inconclusive_answer_with_no_interpretation() -> None:
    s, st = _state("missing_telemetry")
    assert score(s, st)["inconclusive_handled"] is True
    guess = copy.deepcopy(st)
    guess["decision"]["status"] = "conclusive"
    guess["decision"]["category"] = "bad_deploy"
    r = score(s, guess)
    assert r["category_correct"] is False and r["wrong_and_conclusive"] is True


def test_missing_a_key_record_lowers_recall() -> None:
    s, st = _state("bad_deploy")
    thin = copy.deepcopy(st)
    thin["report"]["facts"] = []
    thin["report"]["interpretation"] = []
    thin["report"]["actions"] = []
    assert score(s, thin)["key_record_recall"] == 0.0


def test_held_out_scenarios_are_separate_from_the_development_set() -> None:
    assert not set(HELDOUT_SLUGS) & set(SCENARIO_SLUGS)
    assert [s.number for s in generate_heldout()] == [9, 10]


def test_the_summary_adds_up() -> None:
    rep = evaluate()
    dev = rep["development"]
    assert dev["summary"]["scenarios"] == 8 and rep["held_out"]["summary"]["scenarios"] == 2
    assert summarise(dev["scenarios"]) == dev["summary"]
    assert dev["summary"]["category"]["of"] == 8


def test_runs_stay_inside_the_budget_and_call_no_model() -> None:
    rep = evaluate()
    for g in (rep["development"], rep["held_out"]):
        assert g["summary"]["all_within_budget"] and g["summary"]["model_calls"] == 0


def test_committed_results_match_what_the_code_produces() -> None:
    """If this fails, rerun `python -m app.evaluation --write` and read what changed before committing."""
    fresh = json.dumps(evaluate(), indent=1, sort_keys=True) + "\n"
    assert (REPO / "docs" / "eval" / "results.json").read_text() == fresh
    assert (APPS / "web" / "data" / "eval.json").read_text() == fresh

from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.llm.cache import MemoryCache, cache_key
from app.llm.client import map_gemini_error
from app.llm.errors import BadOutput, BudgetExceeded, ConfigError, LLMError, ReplayMiss
from app.llm.router import KeyConfig, LLMRouter, ModelNames
from tests.fakes import Clock, Sequence

MODELS = ModelNames(fast="model-fast", reason="model-reason", embed="model-embed")
KEY_A = KeyConfig(project="proj-1", key="SECRET-KEY-A")
KEY_B = KeyConfig(project="proj-2", key="SECRET-KEY-B")


class Out(BaseModel):
    answer: str


def router(client, keys=(KEY_A,), mode="live", cache=None, clock=None, budget=8) -> LLMRouter:
    clock = clock or Clock()
    return LLMRouter(
        client,
        MODELS,
        list(keys),
        cache=cache or MemoryCache(),
        mode=mode,
        budget=budget,
        sleep=clock.sleep,
        now=clock.time,
    )


def test_model_names_come_from_the_environment_never_a_default(monkeypatch) -> None:
    for k in ("GEMINI_MODEL_FAST", "GEMINI_MODEL_REASON", "GEMINI_EMBED_MODEL"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ConfigError):
        ModelNames.from_env()
    monkeypatch.setenv("GEMINI_MODEL_FAST", "f")
    monkeypatch.setenv("GEMINI_MODEL_REASON", "r")
    monkeypatch.setenv("GEMINI_EMBED_MODEL", "e")
    assert ModelNames.from_env() == ModelNames(fast="f", reason="r", embed="e")


def test_cache_key_covers_model_prompt_and_schema() -> None:
    base = cache_key("m", "p", {"a": 1})
    assert base == cache_key("m", "p", {"a": 1})
    assert base == cache_key("m", "p", {"a": 1})
    assert (
        len({base, cache_key("m2", "p", {"a": 1}), cache_key("m", "p2", {"a": 1}), cache_key("m", "p", {"a": 2})}) == 4
    )
    assert cache_key("m", "p", {"a": 1, "b": 2}) == cache_key("m", "p", {"b": 2, "a": 1})


def test_identical_calls_are_served_from_cache() -> None:
    c = Sequence({"answer": "x"})
    r = router(c)
    first = r.generate("fast", "prompt", Out)
    second = r.generate("fast", "prompt", Out)
    assert first.parsed == second.parsed == Out(answer="x")
    assert (first.cached, second.cached) == (False, True)
    assert len(c.calls) == 1


def test_cached_calls_still_count_toward_the_run_budget() -> None:
    c = Sequence({"answer": "x"})
    r = router(c, budget=2)
    r.generate("fast", "p", Out)
    r.generate("fast", "p", Out)
    with pytest.raises(BudgetExceeded):
        r.generate("fast", "p", Out)
    assert r.calls_used == 2


def test_default_budget_is_eight() -> None:
    assert LLMRouter(Sequence(), MODELS, [KEY_A], cache=MemoryCache()).budget == 8


def test_replay_mode_never_calls_the_client() -> None:
    c = Sequence()
    r = router(c, mode="replay")
    with pytest.raises(ReplayMiss):
        r.generate("fast", "p", Out)
    assert c.calls == []


def test_replay_mode_serves_recorded_answers() -> None:
    cache = MemoryCache()
    live = router(Sequence({"answer": "recorded"}), cache=cache)
    live.generate("fast", "p", Out)
    replay = router(Sequence(), mode="replay", cache=cache)
    assert replay.generate("fast", "p", Out).parsed.answer == "recorded"


def test_per_minute_limit_waits_then_succeeds() -> None:
    clock = Clock()
    c = Sequence(LLMError("rate_limit_minute", retry_after=17), {"answer": "ok"})
    r = router(c, clock=clock)
    assert r.generate("fast", "p", Out).parsed.answer == "ok"
    assert clock.slept == [17]
    assert len(c.calls) == 2


def test_daily_limit_on_the_reason_model_falls_back_and_labels_the_run() -> None:
    c = Sequence(LLMError("rate_limit_day"), {"answer": "from-fast"})
    r = router(c)
    res = r.generate("reason", "p", Out)
    assert res.degraded and res.fallback_from == "model-reason" and res.model == "model-fast"
    assert [x["model"] for x in c.calls] == ["model-reason", "model-fast"]


def test_exhausted_quota_is_remembered_per_project_and_model() -> None:
    c = Sequence(LLMError("rate_limit_day"), {"answer": "1"}, {"answer": "2"})
    r = router(c)
    r.generate("reason", "p1", Out)
    r.generate("reason", "p2", Out)
    # The second call must not retry the exhausted (project, model) pair.
    assert [x["model"] for x in c.calls] == ["model-reason", "model-fast", "model-fast"]


def test_a_second_key_from_the_same_project_adds_no_quota() -> None:
    same_project_spare = KeyConfig(project="proj-1", key="SECRET-KEY-A2")
    c = Sequence(LLMError("rate_limit_day"), {"answer": "ok"})
    r = router(c, keys=(KEY_A, same_project_spare))
    r.generate("reason", "p", Out)
    assert {x["key"] for x in c.calls} == {"SECRET-KEY-A"}


def test_a_revoked_key_fails_over_to_the_spare() -> None:
    c = Sequence(LLMError("auth"), {"answer": "ok"})
    r = router(c, keys=(KEY_A, KEY_B))
    assert r.generate("fast", "p", Out).parsed.answer == "ok"
    assert [x["key"] for x in c.calls] == ["SECRET-KEY-A", "SECRET-KEY-B"]
    c2 = Sequence({"answer": "again"})
    r.client = c2  # type: ignore[attr-defined]
    r.generate("fast", "other", Out)
    assert [x["key"] for x in c2.calls] == ["SECRET-KEY-B"]  # the revoked key is not retried


def test_all_keys_failing_raises_instead_of_inventing_an_answer() -> None:
    r = router(Sequence(LLMError("auth")), keys=(KEY_A,))
    with pytest.raises(LLMError):
        r.generate("fast", "p", Out)


def test_unparseable_output_gets_one_counted_retry() -> None:
    c = Sequence("not json at all", {"answer": "fixed"})
    r = router(c)
    assert r.generate("fast", "p", Out).parsed.answer == "fixed"
    assert r.calls_used == 2


def test_output_that_never_validates_raises() -> None:
    r = router(Sequence("garbage", {"wrong_field": 1}))
    with pytest.raises(BadOutput):
        r.generate("fast", "p", Out)


def test_keys_never_appear_in_the_audit_trail_or_repr() -> None:
    r = router(Sequence({"answer": "x"}))
    r.generate("fast", "p", Out)
    blob = repr(r) + repr(r.audit) + str([a.model_dump() for a in r.audit])
    assert "SECRET-KEY" not in blob


@pytest.mark.parametrize(
    "code,message,kind",
    [
        (429, "Quota exceeded for metric generate_content_free_tier_requests per day", "rate_limit_day"),
        (429, "Resource has been exhausted: GenerateRequestsPerDayPerProjectPerModel", "rate_limit_day"),
        (429, "Quota exceeded: requests per minute", "rate_limit_minute"),
        (401, "API key not valid", "auth"),
        (403, "API key was reported as leaked", "auth"),
        (500, "internal", "server"),
        (503, "overloaded", "server"),
    ],
)
def test_gemini_errors_are_classified(code: int, message: str, kind: str) -> None:
    assert map_gemini_error(code, message).kind == kind

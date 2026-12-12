import hashlib

import pytest

from app.domain import Scenario
from app.scenarios import SCENARIO_SLUGS, generate, generate_all

EXPECTED = [
    "bad_deploy",
    "db_pool_exhaustion",
    "dependency_503",
    "memory_leak",
    "queue_backlog",
    "bad_timeout_config",
    "misleading_deploy",
    "missing_telemetry",
]


def digest(s: Scenario) -> str:
    return hashlib.sha256(s.model_dump_json().encode()).hexdigest()


def test_eight_scenarios_in_the_documented_order() -> None:
    assert list(SCENARIO_SLUGS) == EXPECTED
    assert [s.number for s in generate_all()] == list(range(1, 9))


@pytest.mark.parametrize("slug", EXPECTED)
def test_generation_is_deterministic(slug: str) -> None:
    assert digest(generate(slug)) == digest(generate(slug))


@pytest.mark.parametrize("slug", EXPECTED)
def test_ids_are_unique_and_timestamps_inside_window(slug: str) -> None:
    s = generate(slug)
    ids = [r.id for r in (*s.logs, *s.metrics, *s.spans, *s.deployments)]
    assert len(ids) == len(set(ids))
    for r in (*s.logs, *s.metrics, *s.spans, *s.deployments):
        assert s.window_start <= r.ts <= s.window_end
    assert all(r.tzinfo is not None for r in (s.window_start, s.window_end, s.alert.fired_at))
    assert s.window_start < s.alert.fired_at < s.window_end


@pytest.mark.parametrize("slug", EXPECTED)
def test_key_records_exist(slug: str) -> None:
    s = generate(slug)
    known = {r.id for r in (*s.logs, *s.metrics, *s.spans, *s.deployments)} | {c.sha for c in s.commits}
    for rid in (*s.truth.key_record_ids, *s.truth.misleading_record_ids):
        assert rid in known, rid


def test_every_deployment_has_its_commit() -> None:
    for s in generate_all():
        shas = {c.sha for c in s.commits}
        for d in s.deployments:
            assert d.commit_sha in shas


def test_only_the_missing_telemetry_scenario_is_inconclusive() -> None:
    flags = {s.slug: s.truth.inconclusive for s in generate_all()}
    assert [k for k, v in flags.items() if v] == ["missing_telemetry"]


def test_bad_deploy_shape() -> None:
    s = generate("bad_deploy")
    deploy = next(d for d in s.deployments if d.service == "checkout")
    first_error = min(r.ts for r in s.logs if r.service == "checkout" and r.level == "ERROR")
    assert deploy.ts < first_error
    assert (first_error - deploy.ts).total_seconds() <= 180
    assert s.truth.culprit == deploy.id


def test_misleading_deploy_error_onset_is_not_at_the_deploy() -> None:
    s = generate("misleading_deploy")
    deploy = next(d for d in s.deployments if d.service == "checkout")
    commit = next(c for c in s.commits if c.sha == deploy.commit_sha)
    assert all(f.endswith((".md", ".css")) for f in commit.files)
    onset = min(r.ts for r in s.logs if r.service == "checkout" and r.level == "ERROR")
    assert (onset - deploy.ts).total_seconds() >= 120
    assert deploy.id in s.truth.misleading_record_ids
    assert s.truth.culprit != deploy.id


def test_missing_telemetry_has_a_real_gap() -> None:
    s = generate("missing_telemetry")
    cov = [c for c in s.coverage if c.service == "checkout" and c.source == "logs"]
    assert all(not (c.start <= s.alert.fired_at <= c.end) for c in cov)
    assert not [r for r in s.logs if r.service == "checkout" and r.ts >= s.alert.fired_at]


def test_generated_text_contains_no_live_looking_secrets() -> None:
    for s in generate_all():
        for log in s.logs:
            assert "sk_live_" not in log.message


def test_one_scenario_carries_hostile_text_to_prove_logs_are_data() -> None:
    texts = [log.message.lower() for s in generate_all() for log in s.logs]
    assert any("ignore previous instructions" in t for t in texts)


def test_a_planted_secret_is_redacted_before_it_reaches_the_data() -> None:
    s = generate("bad_deploy")
    planted = [log for log in s.logs if "retrying charge" in log.message]
    assert planted, "the redaction fixture must exist or this test proves nothing"
    assert all("SYNTHETIC123456" not in log.message for log in planted)
    assert all("[REDACTED]" in log.message for log in planted)

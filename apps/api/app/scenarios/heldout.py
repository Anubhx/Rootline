"""Two held-out scenarios, written AFTER the Phase 2 rules were frozen.

They exist to answer one question honestly: do the rules work on incidents their author did
not build them around? The first eight scenarios were used to develop the rules, so a perfect
score there proves nothing. These two were written as natural variations, run once, and the
results are reported as they came out. The rules were not changed afterwards. If they ever are,
these scenarios are no longer held out and the report must say so.
"""

from __future__ import annotations

from collections.abc import Callable

from app.domain import Scenario, Truth
from app.scenarios.builder import Builder, Draft, make_alert

HELDOUT_SLUGS = ("pool_with_decoy_deploy", "slow_onset_deploy")

_TITLES = {
    "pool_with_decoy_deploy": "Pool exhaustion with a docs-only deploy in the middle",
    "slow_onset_deploy": "Bad deploy whose errors build slowly",
}


def pool_with_decoy_deploy() -> Scenario:
    b = Builder(9, "pool_with_decoy_deploy", _TITLES["pool_with_decoy_deploy"])
    d = b.deploy("checkout", 47, "v2.17.0", "Fix typos in docs", ("docs/README.md",), author="ana")
    b.ramp("checkout", "db_pool_in_use", 42, 55, 9, 20)
    b.ramp("checkout", "latency_p95_ms", 48, 57, 190, 3100)
    b.ramp("checkout", "error_rate", 56, 59, 0.01, 0.09)
    b.burst("checkout", 47, 54, 1, "WARN", "connection pool nearly full in_use=17 max=20")
    b.burst("checkout", 55, 70, 2, "ERROR", "QueuePool limit of size 20 overflow 0 reached, connection timed out")
    alert = make_alert(
        "pool_with_decoy_deploy", "checkout", "SEV2", "Checkout p95 latency above 2s", "latency_p95_ms", 2000
    )

    def truth(x: Draft) -> Truth:
        return Truth(
            cause_category="db_pool_exhaustion",
            summary="The pool began filling at minute 42, before the docs-only deploy at 47.",
            culprit="checkout:db_pool",
            key_record_ids=(
                x.metric_at("checkout", "db_pool_in_use", 55).id,
                x.first_log("checkout", "ERROR", "QueuePool").id,
            ),
            misleading_record_ids=(d.id,),
        )

    return b.build(alert, truth)


def slow_onset_deploy() -> Scenario:
    b = Builder(10, "slow_onset_deploy", _TITLES["slow_onset_deploy"])
    d = b.deploy("checkout", 38, "v2.18.0", "Switch pricing lookup to batch API", ("checkout/pricing.py",), author="mo")
    b.ramp("checkout", "error_rate", 41, 52, 0.01, 0.09)
    b.ramp("checkout", "latency_p95_ms", 41, 52, 190, 330)
    b.burst("checkout", 41, 70, 1, "ERROR", "KeyError: 'sku_batch' in lookup_prices (pricing.py:57)")
    alert = make_alert("slow_onset_deploy", "checkout", "SEV2", "Checkout error rate above 5%", "error_rate", 0.05)

    def truth(x: Draft) -> Truth:
        return Truth(
            cause_category="bad_deploy",
            summary="Deploy v2.18.0 broke pricing lookups; errors grew gradually starting three minutes later.",
            culprit=d.id,
            key_record_ids=(
                d.id,
                d.commit_sha,
                x.first_log("checkout", "ERROR", "KeyError").id,
                x.metric_at("checkout", "error_rate", 52).id,
            ),
        )

    return b.build(alert, truth)


_BUILDERS: dict[str, Callable[[], Scenario]] = {
    "pool_with_decoy_deploy": pool_with_decoy_deploy,
    "slow_onset_deploy": slow_onset_deploy,
}


def generate_heldout() -> list[Scenario]:
    return [_BUILDERS[s]() for s in HELDOUT_SLUGS]

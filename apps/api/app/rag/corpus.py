"""Synthetic runbooks and postmortems. Invented for this project; describes no real system."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Doc:
    id: str
    kind: str  # runbook | postmortem | architecture
    service: str | None  # None means it applies to every service
    title: str
    updated_on: date
    sections: tuple[tuple[str, str], ...]
    status: str = "current"
    superseded_by: str | None = None


CORPUS: tuple[Doc, ...] = (
    Doc(
        "rb-checkout-rollback",
        "runbook",
        "checkout",
        "Checkout: rolling back a bad release",
        date(2026, 1, 20),
        (
            (
                "When to roll back",
                "Roll back a checkout deploy when errors begin within ten minutes of the release and the failing "
                "requests originate in checkout code. Confirm that no dependency degraded first.",
            ),
            (
                "Rollback steps",
                "Redeploy the previous version from the release dashboard, then watch the checkout error rate and "
                "latency for five minutes. Rollback requires an approver.",
            ),
            (
                "Verify recovery",
                "Error rate returns to baseline within three minutes of the rollback finishing. If it does not, "
                "the release was not the cause; stop and reopen the investigation.",
            ),
        ),
    ),
    Doc(
        "rb-checkout-rollback-legacy",
        "runbook",
        "checkout",
        "Checkout rollback procedure (legacy)",
        date(2024, 3, 2),
        (
            (
                "Rollback steps",
                "Run the old rollback script on the deploy host to roll back the checkout release. This script is "
                "removed and no longer works.",
            ),
            ("Verify recovery", "Check the old dashboard for checkout error rate after the rollback."),
        ),
        status="stale",
        superseded_by="rb-checkout-rollback",
    ),
    Doc(
        "rb-checkout-db-pool",
        "runbook",
        "checkout",
        "Checkout: database connection pool saturation",
        date(2026, 2, 3),
        (
            (
                "Symptoms",
                "Latency climbs, then requests fail with pool limit errors. The pool in-use metric sits at its maximum "
                "and database connection timeouts appear in the logs.",
            ),
            (
                "Mitigation",
                "Raise the pool limit modestly, find connections held open for long transactions, and check for "
                "connections that are never returned. Do not restart the database.",
            ),
        ),
    ),
    Doc(
        "rb-payments-provider-503",
        "runbook",
        "payments",
        "Payments: upstream provider outage",
        date(2026, 1, 11),
        (
            (
                "Symptoms",
                "Payments returns 503 Service Unavailable from the upstream provider. Services that call payments, "
                "including checkout, show errors that name payments.",
            ),
            (
                "Mitigation",
                "Escalate to the payments owner, check the provider status page, and enable degraded checkout mode "
                "if available. Do not roll back downstream services that did not change.",
            ),
        ),
    ),
    Doc(
        "rb-checkout-memory",
        "runbook",
        "checkout",
        "Checkout: memory growth and container restarts",
        date(2026, 2, 14),
        (
            (
                "Symptoms",
                "Memory climbs steadily, garbage collection pauses lengthen, and the container is OOMKilled and restarts.",
            ),
            (
                "Mitigation",
                "Restart to restore service, then roll back the release that introduced the growth. Capture a heap "
                "profile before restarting if possible.",
            ),
        ),
    ),
    Doc(
        "rb-orders-queue",
        "runbook",
        "orders-worker",
        "Orders worker: queue backlog",
        date(2026, 1, 30),
        (
            ("Symptoms", "Queue depth grows while processing rate stays flat. Arrival rate exceeds worker capacity."),
            (
                "Mitigation",
                "Scale consumers to match the arrival rate. Check shared dependencies before scaling so extra "
                "workers do not overload them.",
            ),
        ),
    ),
    Doc(
        "rb-client-timeouts",
        "runbook",
        None,
        "Client timeouts and retry configuration",
        date(2026, 2, 1),
        (
            (
                "Symptoms",
                "A service logs timed out after a few hundred milliseconds while the dependency it calls is healthy "
                "and its error rate has not risen. A recent config change often explains it.",
            ),
            (
                "Mitigation",
                "Revert the configuration change that lowered the timeout. A client timeout must exceed the "
                "dependency's p95 latency.",
            ),
        ),
    ),
    Doc(
        "rb-telemetry-gaps",
        "runbook",
        None,
        "Telemetry collection outage",
        date(2026, 2, 8),
        (
            (
                "Symptoms",
                "Logs, metrics and traces for a service stop arriving. Alerts may still fire from external probes. "
                "Missing telemetry is not evidence the service is healthy.",
            ),
            (
                "Mitigation",
                "Restore the collector first. Until data returns, do not attribute the incident to any change: the "
                "investigation is inconclusive. Record which sources went silent and when.",
            ),
        ),
    ),
    Doc(
        "rb-general-triage",
        "runbook",
        None,
        "First ten minutes of an incident",
        date(2026, 1, 5),
        (
            (
                "Triage",
                "Identify the affected service and customer journey, establish when it began, and list changes in the "
                "preceding hour. A change near the start is a lead to test, not a conclusion.",
            ),
            ("Communicate", "Post a status update within ten minutes and name an incident commander."),
        ),
    ),
    Doc(
        "pm-2025-11-checkout-null-discount",
        "postmortem",
        "checkout",
        "Postmortem: checkout 500s after a discount refactor",
        date(2025, 11, 20),
        (
            (
                "What happened",
                "A checkout release changed discount handling and a missing value caused a null dereference. "
                "Errors started one minute after deploy.",
            ),
            ("What we learned", "Rolling back fixed it within four minutes. Add tests for orders without a discount."),
        ),
    ),
    Doc(
        "pm-2025-08-payments-503",
        "postmortem",
        "payments",
        "Postmortem: payments provider outage",
        date(2025, 8, 9),
        (
            (
                "What happened",
                "The upstream provider returned 503 for forty minutes. A checkout deploy that morning was "
                "suspected but was unrelated.",
            ),
            ("What we learned", "Check whether the dependency degraded first before blaming a recent deploy."),
        ),
    ),
    Doc(
        "pm-2025-06-pool-leak",
        "postmortem",
        "checkout",
        "Postmortem: pool exhaustion from unclosed connections",
        date(2025, 6, 17),
        (
            (
                "What happened",
                "A code path leaked database connections until the pool reached its limit and requests timed out.",
            ),
            ("What we learned", "Alert on pool utilisation above ninety percent, before errors begin."),
        ),
    ),
)

# Ground truth for the retrieval evaluation: which document should rank first per cause.
EXPECTED_DOC = {
    "bad_deploy": "rb-checkout-rollback",
    "db_pool_exhaustion": "rb-checkout-db-pool",
    "dependency_503": "rb-payments-provider-503",
    "memory_leak": "rb-checkout-memory",
    "queue_backlog": "rb-orders-queue",
    "bad_timeout_config": "rb-client-timeouts",
    "insufficient_evidence": "rb-telemetry-gaps",
}

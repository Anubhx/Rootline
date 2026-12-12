"""Model-free generators. They turn the code's own findings into the same shapes the model returns.

The public demo runs on these, and every model-driven run falls back to them when the model is
unavailable, so the product never depends on Gemini quota to say something true.
"""

from __future__ import annotations

from typing import Any

from app.agent.schemas import Action, Claim, HypothesesOut, Hypothesis, InterpClaim, ReportOut

UNKNOWNS = [
    "Customer impact was not measured; only service telemetry was examined.",
    "Only the alerting service and its direct dependencies were examined.",
]


def offline_hypotheses(finding: dict[str, Any], ruled_out: list[dict[str, Any]]) -> HypothesesOut:
    ids = [i for r in finding["reasons"] for i in r["evidence_ids"]]
    hyps = [
        Hypothesis(
            claim=finding["summary"],
            category=finding["category"],
            supporting_ids=list(dict.fromkeys(ids)),
            prediction="Records cited below agree.",
        )
    ]
    for r in ruled_out[:2]:
        hyps.append(
            Hypothesis(
                claim=f"{r['candidate']} caused the failure",
                category="bad_deploy",
                contradicting_ids=list(r["evidence_ids"]),
                prediction="Failure follows this change.",
            )
        )
    return HypothesesOut(hypotheses=hyps[:3])


def _action(decision: dict[str, Any], incident: dict[str, Any], ids: list[str]) -> list[Action]:
    cat, culprit, svc = decision["category"], decision["culprit"] or "", incident["service"]
    if cat == "bad_deploy":
        return [
            Action(
                title=f"Roll back {svc} to the version before {culprit.split(':')[-1]}",
                kind="write",
                risk="Brief capacity dip while pods restart; discount changes in that release are removed.",
                rollback_path=f"Redeploy {culprit.split(':')[-1]} once the fix is merged.",
                evidence_ids=ids,
            )
        ]
    if cat == "bad_timeout_config":
        return [
            Action(
                title=f"Revert config change {culprit.split(':')[-1]} on {svc}",
                kind="write",
                risk="Restores the previous timeout; any other settings in the change revert too.",
                rollback_path="Re-apply the config change with a corrected timeout.",
                evidence_ids=ids,
            )
        ]
    if cat == "db_pool_exhaustion":
        return [
            Action(
                title=f"Raise the {svc} connection pool limit and review long-held connections",
                kind="write",
                risk="More connections raise load on the database.",
                rollback_path="Set the pool limit back to its previous value.",
                evidence_ids=ids,
            )
        ]
    if cat == "dependency_503":
        return [
            Action(
                title=f"Escalate to the owner of {culprit} and enable degraded checkout if available",
                kind="write",
                risk="Sends a page and may change customer-facing behaviour.",
                rollback_path="Disable degraded mode once the dependency recovers.",
                evidence_ids=ids,
            )
        ]
    if cat == "memory_leak":
        return [
            Action(
                title=f"Restart {svc} and roll back the release that introduced growth",
                kind="write",
                risk="Restarts drop in-flight requests.",
                rollback_path="Redeploy the previous release.",
                evidence_ids=ids,
            )
        ]
    if cat == "queue_backlog":
        return [
            Action(
                title=f"Scale {svc} consumers to match the arrival rate",
                kind="write",
                risk="More consumers raise load on shared dependencies.",
                rollback_path="Scale back to the previous replica count.",
                evidence_ids=ids,
            )
        ]
    return []


def offline_report(
    *,
    decision: dict[str, Any],
    finding: dict[str, Any],
    ruled_out: list[dict[str, Any]],
    timeline: list[dict[str, Any]],
    incident: dict[str, Any],
    passages: list[dict[str, Any]] | None = None,
) -> ReportOut:
    inconclusive = decision["status"] == "inconclusive"
    facts = [Claim(text=e["title"], evidence_ids=list(e["evidence_ids"])) for e in timeline if e["evidence_ids"]][:8]
    facts += [
        Claim(text=r["text"], evidence_ids=list(r["evidence_ids"])) for r in finding["reasons"] if r["evidence_ids"]
    ]
    for p in (passages or [])[:2]:
        note = f" (STALE: superseded by {p['superseded_by']})" if p["stale"] else ""
        facts.append(Claim(text=f"Runbook match: {p['title']} / {p['heading']}{note}", evidence_ids=[p["id"]]))
    interp: list[InterpClaim] = []
    actions: list[Action] = []
    unknowns = list(UNKNOWNS)
    if inconclusive:
        actions.append(
            Action(
                title=f"Restore {incident['service']} log and metric collection, then re-run this investigation",
                kind="read",
                risk="None: read-only.",
                rollback_path="n/a",
                evidence_ids=[incident["alert_id"]],
            )
        )
        unknowns.insert(0, f"What changed on {incident['service']} after telemetry stopped is unknown.")
        headline = "Inconclusive: the evidence is not enough to name a cause."
    else:
        interp.append(
            InterpClaim(
                text=finding["summary"],
                evidence_ids=list(finding["evidence_ids"]),
                confidence=decision["confidence"],
                confidence_reason=decision["confidence_reason"],
            )
        )
        actions = _action(decision, incident, list(finding["evidence_ids"]))
        headline = finding["summary"]
        for r in ruled_out:
            unknowns.append(f"Set aside: {r['candidate']}. {r['reason']}")
    return ReportOut(
        headline=headline,
        status=decision["status"],
        category=decision["category"],
        facts=facts,
        interpretation=interp,
        actions=actions,
        unknowns=unknowns,
    )

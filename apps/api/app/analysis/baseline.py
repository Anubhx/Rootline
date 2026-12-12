"""Rule-based investigator. Deterministic, no model, at most 20 tool calls.

It exists for three reasons: it is the baseline the model-driven graph must beat,
it computes the facts (onsets, deltas, ratios) the model is only allowed to
interpret, and it keeps the demo useful when no Gemini quota is available.

Rules are generic signal checks, not scenario lookups, but they were written
while looking at the eight development scenarios. Treat accuracy on those as a
regression result, not as evidence of generalisation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.analysis.models import (
    BaselineReport,
    Confidence,
    Finding,
    Reason,
    Rejected,
)
from app.analysis.onset import detect_onset
from app.analysis.timeline import build_timeline
from app.domain import Deployment, LogRecord, MetricPoint
from app.tools.gateway import ToolGateway, ToolResult

LOOKBACK = timedelta(hours=1)
DEPLOY_WINDOW = timedelta(minutes=10)  # a deploy this close before onset is a candidate
CONCURRENT = timedelta(seconds=60)  # dependency onset within this of ours counts as "first"
POOL_SATURATION = 0.95
RESOURCE_METRICS = (
    "memory_mb",
    "db_pool_in_use",
    "db_pool_max",
    "queue_depth",
    "enqueued_per_min",
    "processed_per_min",
)


@dataclass(frozen=True)
class IncidentContext:
    service: str
    fired_at: datetime
    alert_id: str = "alert:unknown"

    @property
    def window_start(self) -> datetime:
        return self.fired_at - LOOKBACK


@dataclass
class _Obs:
    ctx: IncidentContext
    gw: ToolGateway
    failed: list[str] = field(default_factory=list)
    seen: dict[str, Any] = field(default_factory=dict)  # evidence id -> record

    def call(self, tool: str, **kw: Any) -> ToolResult[Any]:
        res = self.gw.call(tool, **kw)
        if res.status == "failed":
            self.failed.append(f"{tool}({kw.get('service', '')}): {res.error}")
        for r in res.records:
            rid = getattr(r, "id", None) or getattr(r, "sha", None)
            if rid:
                self.seen[rid] = r
        return res

    def window(self) -> dict[str, datetime]:
        return {"start": self.ctx.window_start, "end": self.ctx.fired_at}

    def metric(self, service: str, name: str) -> ToolResult[MetricPoint]:
        return self.call("get_metrics", service=service, metric=name, **self.window())

    def errors(self, service: str, limit: int = 200) -> ToolResult[LogRecord]:
        return self.call("get_logs", service=service, level="ERROR", limit=limit, **self.window())


def R(text: str, evidence_ids: tuple[str, ...] = ()) -> Reason:
    return Reason(text=text, evidence_ids=evidence_ids)


def Rj(candidate: str, reason: str, evidence_ids: tuple[str, ...] = ()) -> Rejected:  # noqa: N802
    return Rejected(candidate=candidate, reason=reason, evidence_ids=evidence_ids)


def _first(logs: tuple[LogRecord, ...], needle: str) -> LogRecord | None:
    n = needle.lower()
    return next((r for r in logs if n in r.message.lower()), None)


def _band(reasons: list[Reason], contradicted: bool, sources: int) -> tuple[Confidence, str]:
    """Confidence from counted facts: independent reasons and distinct record types."""
    n = len(reasons)
    if contradicted or n == 0:
        return "low", "Evidence is contradicted or absent."
    if n >= 3 and sources >= 3:
        return "high", f"{n} independent signals across {_n(sources, 'kind')} of record agree."
    if n >= 2:
        return "medium", f"{n} signals agree, across {_n(sources, 'kind')} of record."
    return "low", "Only one signal supports this."


def _n(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _kinds(ids: tuple[str, ...]) -> int:
    return len({i.split(":")[0] if ":" in i else "commit" for i in ids})


def _finding(
    category: str, culprit: str | None, summary: str, reasons: list[Reason], contradicted: bool = False
) -> Finding:
    ids = tuple(dict.fromkeys(i for r in reasons for i in r.evidence_ids))
    conf, why = _band(reasons, contradicted, _kinds(ids))
    return Finding(
        category=category,
        culprit=culprit,
        summary=summary,
        confidence=conf,
        confidence_reason=why,
        reasons=tuple(reasons),
        evidence_ids=ids,
    )


def _inconclusive(reasons: list[Reason], summary: str) -> Finding:
    ids = tuple(dict.fromkeys(i for r in reasons for i in r.evidence_ids))
    return Finding(
        category="insufficient_evidence",
        culprit=None,
        summary=summary,
        confidence="low",
        confidence_reason="Inconclusive is the honest answer: the available records cannot distinguish between causes.",
        reasons=tuple(reasons),
        evidence_ids=ids,
    )


def run_baseline(gw: ToolGateway, ctx: IncidentContext) -> BaselineReport:
    o = _Obs(ctx, gw)
    svc = ctx.service

    # ---- gather (bounded: about 17 calls) ------------------------------------------------
    service = o.call("get_service", service=svc)
    deps = service.records[0].dependencies if service.records else ()
    err_m = o.metric(svc, "error_rate")
    lat_m = o.metric(svc, "latency_p95_ms")
    err_l = o.errors(svc)
    deploys = o.call("get_deployments", service=svc, **o.window())
    commits = {
        d.commit_sha: c.records[0]
        for d in deploys.records
        if (c := o.call("get_commits", service=svc, sha=d.commit_sha)).records
    }
    dep_err = {d: o.metric(d, "error_rate") for d in deps}
    dep_logs = {d: o.errors(d, limit=50) for d in deps}
    res = {name: o.metric(svc, name) for name in RESOURCE_METRICS}

    err_onset = detect_onset(err_m.records)
    lat_onset = detect_onset(lat_m.records)
    dep_onset = {d: detect_onset(r.records) for d, r in dep_err.items()}
    first_error = err_l.records[0] if err_l.records else None
    onset_ts = err_onset.ts if err_onset else (first_error.ts if first_error else None)
    deploy_list: tuple[Deployment, ...] = deploys.records

    rejected: list[Rejected] = []
    reasons: list[Reason] = []
    finding: Finding

    # ---- rule 0: can we even see the failing service? ------------------------------------
    last_metric = err_m.records[-1].ts if err_m.records else None
    blind = (
        err_m.status in ("no_coverage", "failed")
        or err_l.status == "failed"
        or (last_metric is not None and ctx.fired_at - last_metric > timedelta(minutes=10))
    )
    if blind:
        why = []
        if o.failed:
            why.append(R("A tool call failed, so absence of data is not evidence: " + "; ".join(o.failed[:3])))
        if err_m.status == "no_coverage" or (last_metric and ctx.fired_at - last_metric > timedelta(minutes=10)):
            ids = tuple(p.id for p in err_m.records[-1:])
            gap = last_metric.strftime("%H:%M") if last_metric else "the start of the window"
            why.append(
                R(
                    f"Telemetry for {svc} stops at {gap}, before the alert fired "
                    f"at {ctx.fired_at:%H:%M}; there is no data to test any cause against.",
                    ids,
                )
            )
        for d in deploy_list:
            rejected.append(
                Rj(
                    d.id,
                    f"Deploy {d.version} on {svc} precedes the alert, but with no telemetry after "
                    f"it, nothing shows it changed behaviour. Timing alone is not evidence.",
                    (d.id,),
                )
            )
        finding = _inconclusive(why, f"Cannot determine the cause: {svc} telemetry is missing or a tool failed.")
        return _report(
            o,
            ctx,
            finding,
            rejected,
            deploy_list,
            err_onset,
            lat_onset,
            dep_onset,
            first_error,
            err_l,
            res,
            blind_at=last_metric,
            blind=True,
        )

    # ---- rule 1: connection pool exhaustion ------------------------------------------------
    pool, pmax = res["db_pool_in_use"].records, res["db_pool_max"].records
    pool_log = _first(err_l.records, "pool")
    if pool and pmax and pool_log:
        cap = pmax[-1].value
        hit = next((p for p in pool if p.value >= POOL_SATURATION * cap), None)
        if hit:
            reasons = [
                R(f"{svc} database pool reached {hit.value:.0f} of {cap:.0f} connections.", (hit.id, pmax[-1].id)),
                R(f'{svc} logged a pool-limit error: "{pool_log.message[:90]}".', (pool_log.id,)),
            ]
            if lat_onset:
                reasons.append(
                    R(
                        f"p95 latency rose from {lat_onset.ts:%H:%M}, consistent with "
                        "requests queuing for a connection.",
                        (lat_onset.id,),
                    )
                )
            finding = _finding(
                "db_pool_exhaustion", f"{svc}:db_pool", f"{svc}'s database connection pool is saturated.", reasons
            )
            _note_deploys(
                rejected,
                deploy_list,
                onset_ts or hit.ts,
                "pool saturation explains the failure and this change is not near the onset",
            )
            return _report(
                o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res
            )

    # ---- rule 2: memory growth ending in a kill --------------------------------------------
    mem = res["memory_mb"].records
    mem_onset = detect_onset(mem)
    oom = _first(err_l.records, "oomkilled") or _first(err_l.records, "restart")
    if mem_onset and oom:
        peak = max(mem, key=lambda p: p.value)
        reasons = [
            R(
                f"{svc} memory rose from {mem[0].value:.0f}MB to {peak.value:.0f}MB without levelling off.",
                (mem_onset.id, peak.id),
            ),
            R(f'The container was killed or restarted: "{oom.message[:90]}".', (oom.id,)),
        ]
        near = [d for d in deploy_list if timedelta(0) <= mem_onset.ts - d.ts <= DEPLOY_WINDOW]
        if near:
            c = commits.get(near[0].commit_sha)
            reasons.append(
                R(
                    f"Growth began {_n(int((mem_onset.ts - near[0].ts).total_seconds() // 60), 'minute')} after "
                    f"deploy {near[0].version}"
                    + (f' ("{c.message}")' if c else "")
                    + ", a likely origin but not proven by timing alone.",
                    (near[0].id,) + ((c.sha,) if c else ()),
                )
            )
        finding = _finding(
            "memory_leak", f"{svc}:memory", f"{svc} memory grows steadily until the container is killed.", reasons
        )
        return _report(o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res)

    # ---- rule 3: queue backlog (demand above capacity) --------------------------------------
    q, enq, prc = res["queue_depth"].records, res["enqueued_per_min"].records, res["processed_per_min"].records
    q_onset, enq_onset = detect_onset(q), detect_onset(enq)
    if q_onset and enq_onset and prc and enq[-1].value > 1.3 * prc[-1].value and not detect_onset(prc):
        reasons = [
            R(f"Queue depth grew from {q[0].value:.0f} to {q[-1].value:.0f}.", (q_onset.id, q[-1].id)),
            R(
                f"Arrivals rose to {enq[-1].value:.0f}/min while processing stayed near {prc[-1].value:.0f}/min.",
                (enq_onset.id, prc[-1].id),
            ),
        ]
        finding = _finding(
            "queue_backlog", f"{svc}:capacity", f"{svc} receives more work than it can process.", reasons
        )
        _note_deploys(
            rejected, deploy_list, q_onset.ts, "throughput did not change; the backlog is explained by arrival rate"
        )
        return _report(o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res)

    # ---- rule 4: timeout after a change, dependency healthy ---------------------------------
    timeout = _first(err_l.records, "timed out after")
    healthy_deps = all(dep_onset[d] is None for d in deps)
    if timeout and deps and healthy_deps:
        before = [d for d in deploy_list if d.ts <= timeout.ts and timeout.ts - d.ts <= DEPLOY_WINDOW]
        if before:
            d = before[-1]
            c = commits.get(d.commit_sha)
            reasons = [
                R(f'{svc} logged a client timeout: "{timeout.message[:90]}".', (timeout.id,)),
                R(
                    "No dependency shows an error-rate rise, so the callee is not failing.",
                    tuple(p.id for dd in deps for p in dep_err[dd].records[-1:]),
                ),
                R(
                    f"A {d.kind} change ({d.version}) landed "
                    f"{_n(int((timeout.ts - d.ts).total_seconds() // 60), 'minute')} before the first timeout"
                    + (f': "{c.message}".' if c else "."),
                    (d.id,) + ((c.sha,) if c else ()),
                ),
            ]
            finding = _finding(
                "bad_timeout_config",
                d.id,
                f"A recent {d.kind} change made {svc} time out on a healthy dependency.",
                reasons,
            )
            return _report(
                o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res
            )

    # ---- rule 5: a dependency failed first or at the same time ------------------------------
    if err_onset:
        for d in deps:
            do = dep_onset[d]
            dl = dep_logs[d].records[0] if dep_logs[d].records else None
            if do and dl and do.ts <= err_onset.ts + CONCURRENT:
                reasons = [
                    R(
                        f"{d} error rate rose at {do.ts:%H:%M}; {svc}'s rose at {err_onset.ts:%H:%M}. "
                        f"The dependency was not later than {svc}.",
                        (do.id, err_onset.id),
                    ),
                    R(f'{d} itself logs the failure: "{dl.message[:90]}".', (dl.id,)),
                ]
                svc_dep_log = _first(err_l.records, d)
                if svc_dep_log:
                    reasons.append(R(f'{svc} errors name {d}: "{svc_dep_log.message[:70]}".', (svc_dep_log.id,)))
                finding = _finding("dependency_503", d, f"{d} is failing and {svc} is downstream of it.", reasons)
                for dep in deploy_list:
                    if dep.ts <= err_onset.ts:
                        c = commits.get(dep.commit_sha)
                        files = ", ".join(c.files) if c else "unknown files"
                        rejected.append(
                            Rj(
                                dep.id,
                                f"Deploy {dep.version} preceded the onset, but {d} degraded first or at the same "
                                f"time and its errors originate in {d}. The change touched {files}.",
                                (dep.id, do.id) + ((c.sha,) if c else ()),
                            )
                        )
                return _report(
                    o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res
                )

    # ---- rule 6: a code change shortly before our own onset ---------------------------------
    if onset_ts and first_error:
        near = [d for d in deploy_list if d.kind == "code" and timedelta(0) <= onset_ts - d.ts <= DEPLOY_WINDOW]
        if near and healthy_deps:
            d = near[-1]
            c = commits.get(d.commit_sha)
            reasons = [
                R(
                    f"{svc} errors began {int((onset_ts - d.ts).total_seconds())}s after deploy {d.version}.",
                    (d.id,) + ((err_onset.id,) if err_onset else ()),
                ),
                R(f'The first error originates in {svc}: "{first_error.message[:100]}".', (first_error.id,)),
                R(
                    "No dependency shows an earlier or concurrent error rise, so the failure is local.",
                    tuple(p.id for dd in deps for p in dep_err[dd].records[-1:]),
                ),
            ]
            if c:
                reasons.append(R(f'The deployed commit "{c.message}" touches {", ".join(c.files)}.', (c.sha,)))
            finding = _finding("bad_deploy", d.id, f"Deploy {d.version} on {svc} is the most likely cause.", reasons)
            return _report(
                o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res
            )

    finding = _inconclusive(
        [R("No rule matched the observed signals. Absence of a match is not evidence of health.")],
        f"No supported cause found for {svc}.",
    )
    return _report(o, ctx, finding, rejected, deploy_list, err_onset, lat_onset, dep_onset, first_error, err_l, res)


def _note_deploys(rejected: list[Rejected], deploys: tuple[Deployment, ...], onset: datetime, why: str) -> None:
    for d in deploys:
        gap = (onset - d.ts).total_seconds() / 60
        rejected.append(
            Rj(
                d.id,
                f"Deploy {d.version} is {abs(gap):.0f} minutes {'before' if gap > 0 else 'after'} the onset; {why}.",
                (d.id,),
            )
        )


def _report(
    o: _Obs,
    ctx: IncidentContext,
    finding: Finding,
    rejected: list[Rejected],
    deploys: tuple[Deployment, ...],
    err_onset: MetricPoint | None,
    lat_onset: MetricPoint | None,
    dep_onset: dict[str, MetricPoint | None],
    first_error: LogRecord | None,
    err_l: ToolResult[LogRecord],
    res: dict[str, ToolResult[MetricPoint]],
    blind_at: datetime | None = None,
    blind: bool = False,
) -> BaselineReport:
    onsets: list[MetricPoint] = [p for p in (err_onset, lat_onset, *dep_onset.values()) if p]
    for name in ("memory_mb", "queue_depth", "db_pool_in_use"):
        p = detect_onset(res[name].records)
        if p:
            onsets.append(p)
    timeline = build_timeline(
        service=ctx.service,
        fired_at=ctx.fired_at,
        alert_id=ctx.alert_id,
        deploys=deploys,
        onsets=onsets,
        error_logs={ctx.service: err_l.records},
        blind_at=blind_at,
        extra_error_logs=o.seen,
    )
    return BaselineReport(
        finding=finding,
        rejected=tuple(rejected),
        timeline=timeline,
        calls_used=len(o.gw.audit),
        failed_calls=tuple(o.failed),
        evidence_ids=tuple(sorted({*o.seen, ctx.alert_id})),
        records={k: v.model_dump(mode="json") for k, v in o.seen.items()},
        blind=blind,
    )

"""The investigation graph (LangGraph).

intake -> baseline -> plan -> gather -> hypothesise -> test -> gate -> report -> verify

Code does the arithmetic, the tool calls, the decision and the verification. A model, when
configured, is consulted for three things only: which extra queries to run (plan), which
hypotheses to consider (hypothesise) and how to word the report (report). It never decides
whether evidence exists, never picks the conclusion, and any failure falls back to code.
"""

from __future__ import annotations

import operator
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Annotated, Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agent.offline import offline_hypotheses, offline_report
from app.agent.prompts import build_prompt
from app.agent.schemas import CATEGORIES, HypothesesOut, PlanOut, ReportOut, ToolRequest
from app.agent.verify import Decision, verify_report
from app.analysis.baseline import IncidentContext, run_baseline
from app.approvals import AlreadyExecuted, PgApprovals
from app.domain import Alert, Scenario
from app.llm.errors import BadOutput, BudgetExceeded, LLMError, ReplayMiss
from app.llm.router import LLMRouter
from app.rag.search import Retriever
from app.store import InMemoryStore, TelemetryStore
from app.tools.gateway import ToolGateway

NODES = (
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
)
LLM_FAILURES = (LLMError, BadOutput, BudgetExceeded, ReplayMiss)
RUN_SECONDS = 180.0  # hard rule 6


class State(TypedDict, total=False):
    incident: dict[str, Any]
    mode: str
    records: dict[str, Any]
    known_ids: list[str]
    finding: dict[str, Any]
    ruled_out: list[dict[str, Any]]
    timeline: list[dict[str, Any]]
    blind: bool
    plan: dict[str, Any]
    hypotheses: list[dict[str, Any]]
    decision: dict[str, Any]
    report_raw: dict[str, Any]
    passages: list[dict[str, Any]]
    approvals: list[dict[str, Any]]
    report: dict[str, Any]
    tool_audit: list[dict[str, Any]]
    tool_calls_used: int
    llm: dict[str, Any]
    loop: int
    needs_more: bool
    status: str
    events: Annotated[list[dict[str, Any]], operator.add]


@dataclass
class AgentDeps:
    store: TelemetryStore
    alert: Alert
    router: LLMRouter | None = None
    retriever: Retriever | None = None
    approvals: PgApprovals | None = None
    run_seconds: float = RUN_SECONDS
    clock: Callable[[], float] = time.monotonic
    gateway: ToolGateway = field(init=False)
    _started: float | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        self.gateway = ToolGateway(self.store)

    def start(self) -> None:
        if self._started is None:
            self._started = self.clock()

    def expired(self) -> bool:
        """Hard rule 6: a run gets three minutes. Time spent waiting for a human to approve is not counted."""
        return self._started is not None and self.clock() - self._started > self.run_seconds

    @staticmethod
    def of(
        source: Scenario | AgentDeps,
        router: LLMRouter | None = None,
        retriever: Retriever | None = None,
        approvals: PgApprovals | None = None,
    ) -> AgentDeps:
        if isinstance(source, AgentDeps):
            return source
        return AgentDeps(InMemoryStore(source), source.alert, router, retriever, approvals)


def _ev(state: State, type_: str, node: str, **detail: Any) -> dict[str, Any]:
    return {"seq": 0, "type": type_, "node": node, **detail}


def _seq(state: State, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    n = len(state.get("events", []))
    return [{**e, "seq": n + i} for i, e in enumerate(events)]


def build_graph(
    source: Scenario | AgentDeps,
    router: LLMRouter | None = None,
    checkpointer: Any = None,
    retriever: Retriever | None = None,
    approvals: PgApprovals | None = None,
):
    deps = AgentDeps.of(source, router, retriever, approvals)
    rt = deps.router
    ap = deps.approvals
    rv = deps.retriever
    gw = deps.gateway
    alert = deps.alert
    ctx = IncidentContext(service=alert.service, fired_at=alert.fired_at, alert_id=alert.id)

    def llm_meta(state: State, stage: str | None = None, error: str | None = None) -> dict[str, Any]:
        meta = dict(state.get("llm") or {"calls_used": 0, "degraded_stages": [], "models": [], "errors": []})
        meta["degraded_stages"] = list(meta["degraded_stages"])
        meta["errors"] = list(meta["errors"])
        if rt is not None:
            meta["calls_used"] = rt.calls_used
            meta["models"] = sorted({a.model for a in rt.audit})
            if any(a.degraded for a in rt.audit) and "quota_fallback" not in meta["degraded_stages"]:
                meta["degraded_stages"].append("quota_fallback")
        if stage:
            meta["degraded_stages"].append(stage)
        if error:
            meta["errors"].append(error)
        return meta

    def time_up(state: State, ev: list[dict[str, Any]], node: str) -> dict[str, Any] | None:
        """If the run is out of time, say so and return the new meta. A slow run is never mistaken for a clean one."""
        if not deps.expired():
            return None
        meta = llm_meta(state)
        if "time_limit" not in meta["degraded_stages"]:
            meta["degraded_stages"].append("time_limit")
            meta["errors"].append("run time limit reached; model steps skipped")
        ev.append(_ev(state, "llm_degraded", node, error="TimeLimit"))
        return meta

    def audit_events(state: State, node: str, since: int) -> list[dict[str, Any]]:
        return [
            _ev(state, "tool_finished", node, tool=a.tool, status=a.status, n_records=a.n_records)
            for a in gw.audit[since:]
        ]

    # ---- nodes ---------------------------------------------------------------------
    def intake(state: State) -> State:
        deps.start()
        incident = {
            "service": alert.service,
            "alert_id": alert.id,
            "fired_at": alert.fired_at.isoformat(),
            "severity": alert.severity,
            "summary": alert.summary,
        }
        return {
            "incident": incident,
            "mode": "model" if rt is not None else "offline",
            "records": {alert.id: alert.model_dump(mode="json")},
            "loop": 0,
            "status": "running",
            "llm": llm_meta({}),
            "events": _seq(state, [_ev(state, "node_started", "intake")]),
        }

    def baseline(state: State) -> State:
        rep = run_baseline(gw, ctx)
        records = {**state["records"], **rep.records}
        ev = [_ev(state, "node_started", "baseline")] + audit_events(state, "baseline", 0)
        ev.append(_ev(state, "evidence_added", "baseline", count=len(rep.records)))
        return {
            "records": records,
            "known_ids": sorted(records),
            "finding": rep.finding.model_dump(mode="json"),
            "ruled_out": [r.model_dump(mode="json") for r in rep.rejected],
            "timeline": [e.model_dump(mode="json") for e in rep.timeline],
            "blind": rep.blind,
            "tool_audit": [a.model_dump() for a in gw.audit],
            "tool_calls_used": len(gw.audit),
            "events": _seq(state, ev),
        }

    def plan(state: State) -> State:
        ev = [_ev(state, "node_started", "plan")]
        out: dict[str, Any] = {"rationale": "offline: baseline facts only", "extra_requests": []}
        meta = state["llm"]
        late = time_up(state, ev, "plan") if rt is not None and state.get("loop", 0) < 2 else None
        meta = late or meta
        if rt is not None and late is None and state.get("loop", 0) < 2:
            data = {
                "incident": state["incident"],
                "finding_category": state["finding"]["category"],
                "finding_summary": state["finding"]["summary"],
                "ruled_out": state["ruled_out"],
                "services": {},
                "allowed_tools": list(gw._allowed),
                "followup": state.get("loop", 0) > 0,
            }
            task = (
                "Decide whether up to 3 extra read-only queries would help test the finding. Return an empty "
                "list if the baseline facts are enough. Name tool, service and a window in minutes before the alert."
            )
            try:
                res = rt.generate("fast", build_prompt(task, data), PlanOut)
                out = res.parsed.model_dump()
                meta = llm_meta(state)
            except LLM_FAILURES as exc:
                meta = llm_meta(state, "plan", type(exc).__name__)
                ev.append(_ev(state, "llm_degraded", "plan", error=type(exc).__name__))
        return {"plan": out, "llm": meta, "events": _seq(state, ev)}

    def gather(state: State) -> State:
        ev = [_ev(state, "node_started", "gather")]
        records = dict(state["records"])
        before = len(gw.audit)
        for raw in state["plan"]["extra_requests"]:
            req = ToolRequest(**raw)
            end = alert.fired_at - timedelta(minutes=req.end_minutes_before_alert)
            start = alert.fired_at - timedelta(minutes=req.start_minutes_before_alert)
            kw: dict[str, Any] = {"service": req.service}
            if req.tool in ("get_logs", "get_metrics", "get_traces", "get_deployments"):
                kw.update(start=start, end=end)
            if req.tool == "get_logs":
                kw.update(level=req.level, contains=req.contains)
            if req.tool == "get_metrics":
                kw["metric"] = req.metric or "error_rate"
            if req.tool == "get_commits":
                kw["sha"] = req.contains
            res = gw.call(req.tool, **{k: v for k, v in kw.items() if v is not None})
            for r in res.records:
                rid = getattr(r, "id", None) or getattr(r, "sha", None)
                if rid:
                    records[rid] = r.model_dump(mode="json")
        ev += audit_events(state, "gather", before)
        return {
            "records": records,
            "known_ids": sorted(records),
            "tool_audit": [a.model_dump() for a in gw.audit],
            "tool_calls_used": len(gw.audit),
            "events": _seq(state, ev),
        }

    def retrieve(state: State) -> State:
        """Runbooks and postmortems. The query is built from code-generated text only, never raw logs."""
        ev = [_ev(state, "node_started", "retrieve")]
        records = dict(state["records"])
        passages: list[dict[str, Any]] = []
        if rv is not None:
            f = state["finding"]
            names = set(deps.store.service_names())
            # Eligible runbooks: the alerting service's, plus the culprit's when the culprit is a service.
            services = list(dict.fromkeys([alert.service] + ([f["culprit"]] if f["culprit"] in names else [])))
            # The query is the code-generated summary alone. Service names would drag in unrelated
            # runbooks (every dependency is a service), and raw log text could be poisoned.
            query = f["summary"]
            for p in rv.search(query, services, k=4):
                dump = {**p.model_dump(), "record_type": "passage"}
                records[p.id] = dump
                passages.append(dump)
            ev.append(_ev(state, "evidence_added", "retrieve", count=len(passages)))
        return {"records": records, "known_ids": sorted(records), "passages": passages, "events": _seq(state, ev)}

    def hypothesise(state: State) -> State:
        ev = [_ev(state, "node_started", "hypothesise")]
        f = state["finding"]
        hyps: HypothesesOut | None = None
        meta = state["llm"]
        late = time_up(state, ev, "hypothesise") if rt is not None else None
        meta = late or meta
        if rt is not None and late is None:
            data = {
                "finding_category": f["category"],
                "finding_summary": f["summary"],
                "finding_evidence_ids": f["evidence_ids"],
                "reasons": f["reasons"],
                "ruled_out": state["ruled_out"],
                "allowed_categories": list(CATEGORIES),
            }
            task = (
                "List up to 3 competing hypotheses about the cause. For each: category from the allowed list, "
                "supporting and contradicting evidence IDs, and a testable prediction."
            )
            try:
                hyps = rt.generate("reason", build_prompt(task, data), HypothesesOut).parsed
                meta = llm_meta(state)
            except LLM_FAILURES as exc:
                meta = llm_meta(state, "hypothesise", type(exc).__name__)
                ev.append(_ev(state, "llm_degraded", "hypothesise", error=type(exc).__name__))
        hyps = hyps or offline_hypotheses(f, state["ruled_out"])
        return {"hypotheses": [h.model_dump() for h in hyps.hypotheses], "llm": meta, "events": _seq(state, ev)}

    def test(state: State) -> State:
        """Code, not a model: every cited ID is checked and each hypothesis gets a status."""
        known = set(state["known_ids"])
        cat = state["finding"]["category"]
        ruled = {r["candidate"] for r in state["ruled_out"]} | {
            i for r in state["ruled_out"] for i in r["evidence_ids"]
        }
        out = []
        for h in state["hypotheses"]:
            valid_for = [i for i in h["supporting_ids"] if i in known]
            valid_against = [i for i in h["contradicting_ids"] if i in known]
            dropped = [i for i in h["supporting_ids"] + h["contradicting_ids"] if i not in known]
            if h["category"] == cat:
                status = "inconclusive" if cat == "insufficient_evidence" else "supported"
            elif ruled & set(h["supporting_ids"] + h["contradicting_ids"]):
                status = "refuted"
            else:
                status = "unsupported"
            out.append(
                {
                    **h,
                    "status": status,
                    "supporting_ids": valid_for,
                    "contradicting_ids": valid_against,
                    "dropped_ids": dropped,
                }
            )
        return {"hypotheses": out, "events": _seq(state, [_ev(state, "node_started", "test")])}

    def gate(state: State) -> State:
        f = state["finding"]
        disagreement = None
        top = state["hypotheses"][0] if state["hypotheses"] else None
        if f["category"] == "insufficient_evidence":
            status, category, culprit = "inconclusive", "insufficient_evidence", None
            conf, why, source = "low", f["confidence_reason"], "rules"
            if (
                not state["blind"]
                and top
                and top["category"] in CATEGORIES
                and top["category"] != "insufficient_evidence"
                and len(top["supporting_ids"]) >= 2
                and len({i.split(":")[0] for i in top["supporting_ids"]}) >= 2
            ):
                # Rules found nothing, but the model proposes a cause backed by two kinds of real record.
                status, category, culprit = "conclusive", top["category"], None
                conf, why, source = (
                    "low",
                    "Proposed by the model and backed by valid records, but no rule confirms it.",
                    "model",
                )
        else:
            status, category, culprit = "conclusive", f["category"], f["culprit"]
            conf, why, source = f["confidence"], f["confidence_reason"], "rules"
            if top and top["category"] != category and top["category"] in CATEGORIES:
                disagreement = (
                    f"The model's leading hypothesis was {top['category']}; the rules found {category}. "
                    "The rules' result stands because it is computed from the records."
                )
        decision = Decision(
            status=status,
            category=category,
            culprit=culprit,
            confidence=conf,
            confidence_reason=why,
            source=source,
            disagreement=disagreement,
        )
        loop = state.get("loop", 0)
        more = (
            status == "inconclusive"
            and not state["blind"]
            and loop == 0
            and rt is not None
            and rt.calls_used + 2 <= rt.budget
        )
        return {
            "decision": decision.model_dump(),
            "needs_more": more,
            "loop": loop + 1 if more else loop,
            "events": _seq(state, [_ev(state, "node_started", "gate")]),
        }

    def report(state: State) -> State:
        ev = [_ev(state, "node_started", "report")]
        f, d = state["finding"], state["decision"]
        rep: ReportOut | None = None
        meta = state["llm"]
        late = time_up(state, ev, "report") if rt is not None else None
        meta = late or meta
        if rt is not None and late is None:
            data = {
                "decision": d,
                "finding_category": f["category"],
                "finding_summary": f["summary"],
                "finding_evidence_ids": f["evidence_ids"],
                "reasons": f["reasons"],
                "timeline": state["timeline"],
                "ruled_out": state["ruled_out"],
                "hypotheses": state["hypotheses"],
                "known_evidence_ids": state["known_ids"][:400],
                "allowed_categories": list(CATEGORIES),
            }
            task = (
                f"Write the incident report. status must be '{d['status']}' and category must be '{d['category']}'. "
                "Facts are things the records show. Interpretation is what you infer, with a confidence band and "
                "reason. Actions are proposals; mark any that change a system as 'write'. List what is unknown."
            )
            try:
                rep = rt.generate("reason", build_prompt(task, data), ReportOut).parsed
                meta = llm_meta(state)
            except LLM_FAILURES as exc:
                meta = llm_meta(state, "report", type(exc).__name__)
                ev.append(_ev(state, "llm_degraded", "report", error=type(exc).__name__))
        rep = rep or offline_report(
            decision=d,
            finding=f,
            ruled_out=state["ruled_out"],
            timeline=state["timeline"],
            incident=state["incident"],
            passages=state.get("passages", []),
        )
        return {"report_raw": rep.model_dump(), "llm": meta, "events": _seq(state, ev)}

    def verify(state: State) -> State:
        known, d = set(state["known_ids"]), Decision(**state["decision"])
        verified = verify_report(ReportOut(**state["report_raw"]), known, d)
        meta = state["llm"]
        if verified.demoted and rt is not None and d.status == "conclusive":
            fallback = offline_report(
                decision=state["decision"],
                finding=state["finding"],
                ruled_out=state["ruled_out"],
                timeline=state["timeline"],
                incident=state["incident"],
                passages=state.get("passages", []),
            )
            retry = verify_report(fallback, known, d)
            # Keep the model's rejections visible: they are the audit trail of what it got wrong.
            retry.rejections = verified.rejections + retry.rejections
            verified = retry
            meta = llm_meta(state, "report", "unverifiable_model_report")
        writes = [a for a in verified.actions if a.requires_approval]
        waiting = ap is not None and bool(writes)
        ev = [
            _ev(state, "node_started", "verify"),
            _ev(state, "report_ready", "verify", status=verified.status, rejected=len(verified.rejections)),
        ]
        if waiting:
            ev.append(_ev(state, "approval_requested", "verify", count=len(writes)))
        return {
            "report": verified.model_dump(),
            "llm": meta,
            "ruled_out": state["ruled_out"],
            "status": "awaiting_approval" if waiting else "complete",
            "events": _seq(state, ev),
        }

    def approve(state: State, config: RunnableConfig) -> State:
        """Writes never run here without an approval row. The graph pauses until a human decides."""
        ev = [_ev(state, "node_started", "approve")]
        writes = [a for a in state["report"]["actions"] if a["requires_approval"]]
        if ap is None or not writes:
            return {"status": "complete", "approvals": [], "events": _seq(state, ev)}
        run_id = config["configurable"]["thread_id"]
        ids = ap.create(run_id, writes)  # idempotent: this node runs again after the pause
        interrupt({"approval_ids": ids})
        results = []
        for aid in ids:
            row = ap.get(aid)
            outcome = None
            if row["decision"] == "approved":
                try:
                    outcome = ap.execute(aid)
                except AlreadyExecuted:
                    outcome = row["execution"]
            results.append(
                {
                    "id": aid,
                    "title": row["proposal"]["title"],
                    "decision": row["decision"],
                    "actor": row["actor"],
                    "reason": row["reason"],
                    "executed": outcome is not None,
                    "outcome": outcome,
                }
            )
            ev.append(_ev(state, "approval_decided", "approve", approval_id=aid, decision=row["decision"]))
            if outcome is not None:
                ev.append(_ev(state, "action_executed", "approve", approval_id=aid))
        return {"approvals": results, "status": "complete", "events": _seq(state, ev)}

    g = StateGraph(State)
    for name, fn in zip(
        NODES, (intake, baseline, plan, gather, retrieve, hypothesise, test, gate, report, verify, approve), strict=True
    ):
        g.add_node(name, fn)
    g.add_edge(START, "intake")
    for a, b in zip(NODES, NODES[1:], strict=False):
        if a != "gate":
            g.add_edge(a, b)
    g.add_conditional_edges(
        "gate", lambda s: "plan" if s.get("needs_more") else "report", {"plan": "plan", "report": "report"}
    )
    g.add_edge("approve", END)
    return g.compile(checkpointer=checkpointer)


def investigate(
    source: Scenario | AgentDeps,
    router: LLMRouter | None = None,
    checkpointer: Any = None,
    thread_id: str = "run",
    retriever: Retriever | None = None,
    approvals: PgApprovals | None = None,
) -> State:
    graph = build_graph(source, router, checkpointer, retriever, approvals)
    cfg = {"configurable": {"thread_id": thread_id}}
    return graph.invoke({}, cfg)

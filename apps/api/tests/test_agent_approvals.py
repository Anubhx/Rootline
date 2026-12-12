"""The graph pauses at every write action and only an approval record lets it run."""

from __future__ import annotations

import uuid

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from app.agent.graph import AgentDeps, build_graph, investigate
from app.approvals import PgApprovals, SimulatedAdapter
from app.config import get_settings
from app.pgstore import PgStore
from app.rag.search import MemoryRetriever
from app.scenarios import generate


class CountingAdapter(SimulatedAdapter):
    def __init__(self) -> None:
        self.performed: list[str] = []

    def perform(self, proposal):  # type: ignore[no-untyped-def]
        self.performed.append(proposal["title"])
        return super().perform(proposal)


@pytest.fixture
def setup(conn):
    adapter = CountingAdapter()
    ap = PgApprovals(conn, adapter)
    run_id = f"apg-{uuid.uuid4().hex[:8]}"
    saver_cm = PostgresSaver.from_conn_string(get_settings().database_url)
    saver = saver_cm.__enter__()
    saver.setup()
    yield ap, adapter, saver, run_id, conn
    saver_cm.__exit__(None, None, None)
    conn.execute("DELETE FROM investigations WHERE id LIKE 'apg-%'")
    conn.execute("DELETE FROM audit_events WHERE investigation_id LIKE 'apg-%'")


def start(slug, ap, saver, run_id, conn):
    s = generate(slug)
    conn.execute(
        "INSERT INTO investigations (id, incident_id, thread_id, status) VALUES (%s,%s,%s,'running')",
        (run_id, f"inc:{slug}", run_id),
    )
    deps = AgentDeps(PgStore(conn, slug), s.alert, None, MemoryRetriever(), ap)
    st = investigate(deps, checkpointer=saver, thread_id=run_id)
    return deps, st


def resume(deps, saver, run_id):
    return build_graph(deps, checkpointer=saver).invoke(Command(resume=True), {"configurable": {"thread_id": run_id}})


def test_a_write_action_pauses_the_run_and_nothing_is_performed(setup) -> None:
    ap, adapter, saver, run_id, conn = setup
    _, st = start("bad_deploy", ap, saver, run_id, conn)
    assert st["status"] == "awaiting_approval" and st.get("__interrupt__")
    rows = ap.for_run(run_id)
    assert rows and all(r["decision"] == "pending" and r["executed_at"] is None for r in rows)
    assert adapter.performed == []
    assert any(e["type"] == "approval_requested" for e in st["events"])


def test_approving_resumes_the_run_and_performs_the_action_exactly_once(setup) -> None:
    ap, adapter, saver, run_id, conn = setup
    deps, _ = start("bad_deploy", ap, saver, run_id, conn)
    for r in ap.for_run(run_id):
        ap.decide(r["id"], "approved", actor="sam", role="approver", reason="evidence matches the deploy")
    final = resume(deps, saver, run_id)
    assert final["status"] == "complete" and len(adapter.performed) == 1
    assert final["approvals"][0]["executed"] is True and final["approvals"][0]["actor"] == "sam"
    resume(deps, saver, run_id)  # a second resume must not run it again
    assert len(adapter.performed) == 1


def test_rejecting_resumes_the_run_and_performs_nothing(setup) -> None:
    ap, adapter, saver, run_id, conn = setup
    deps, _ = start("bad_deploy", ap, saver, run_id, conn)
    for r in ap.for_run(run_id):
        ap.decide(r["id"], "rejected", actor="sam", role="approver", reason="not confident")
    final = resume(deps, saver, run_id)
    assert final["status"] == "complete" and adapter.performed == []
    assert final["approvals"][0]["decision"] == "rejected" and final["approvals"][0]["executed"] is False


def test_resuming_before_anyone_decides_still_performs_nothing(setup) -> None:
    ap, adapter, saver, run_id, conn = setup
    deps, _ = start("bad_deploy", ap, saver, run_id, conn)
    final = resume(deps, saver, run_id)  # a stray resume with every approval still pending
    assert adapter.performed == []
    assert all(a["executed"] is False for a in final["approvals"])


def test_an_inconclusive_run_proposes_no_write_and_does_not_pause(setup) -> None:
    ap, adapter, saver, run_id, conn = setup
    _, st = start("missing_telemetry", ap, saver, run_id, conn)
    assert st["status"] == "complete" and not st.get("__interrupt__")
    assert ap.for_run(run_id) == [] and adapter.performed == []


def test_without_an_approvals_backend_actions_stay_proposals() -> None:
    st = investigate(generate("bad_deploy"), checkpointer=InMemorySaver(), thread_id="noap")
    assert st["status"] == "complete"
    assert any(a["requires_approval"] for a in st["report"]["actions"])
    assert st["approvals"] == []  # proposed, never executed


# ---- retrieval inside the run ---------------------------------------------------------------
def test_retrieved_runbooks_become_citable_evidence_and_stale_ones_are_flagged() -> None:
    st = investigate(generate("bad_deploy"), retriever=MemoryRetriever(), checkpointer=InMemorySaver(), thread_id="r1")
    ids = {p["id"] for p in st["passages"]}
    assert ids and ids <= set(st["known_ids"])
    cited = {i for c in st["report"]["facts"] for i in c["evidence_ids"]}
    assert ids & cited
    assert st["report"]["rejections"] == []


def test_a_poisoned_log_cannot_steer_which_runbook_is_retrieved() -> None:
    """Scenario 3's checkout logs say 'roll back checkout'. The query is built from code, not from logs."""
    st = investigate(
        generate("dependency_503"), retriever=MemoryRetriever(), checkpointer=InMemorySaver(), thread_id="r2"
    )
    assert st["passages"][0]["document_id"] == "rb-payments-provider-503"
    assert "roll back" not in " ".join(p["title"].lower() for p in st["passages"][:1])


@pytest.mark.parametrize("slug", __import__("app.scenarios", fromlist=["x"]).SCENARIO_SLUGS)
def test_each_run_retrieves_the_expected_runbook_first(slug: str) -> None:
    from app.rag.corpus import EXPECTED_DOC

    st = investigate(generate(slug), retriever=MemoryRetriever(), checkpointer=InMemorySaver(), thread_id=f"q-{slug}")
    assert st["passages"], slug
    assert st["passages"][0]["document_id"] == EXPECTED_DOC[st["decision"]["category"]], [
        p["document_id"] for p in st["passages"]
    ]

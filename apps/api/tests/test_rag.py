from __future__ import annotations

import math

import pytest

from app.rag.corpus import CORPUS, EXPECTED_DOC
from app.rag.embed import HashEmbedder, cosine
from app.rag.index import ingest
from app.rag.search import MemoryRetriever, PgRetriever

QUERIES = {
    "bad_deploy": "Deploy v2.14.0 on checkout is the most likely cause.",
    "db_pool_exhaustion": "checkout's database connection pool is saturated.",
    "dependency_503": "payments is failing and checkout is downstream of it.",
    "memory_leak": "checkout memory grows steadily until the container is killed.",
    "queue_backlog": "orders-worker receives more work than it can process.",
    "bad_timeout_config": "A recent config change made checkout time out on a healthy dependency.",
    "insufficient_evidence": "Cannot determine the cause: checkout telemetry is missing or a tool failed.",
}
# Services whose runbooks are eligible: the alerting service, plus the culprit where it differs.
SERVICES = {"queue_backlog": ["orders-worker"], "dependency_503": ["checkout", "payments"]}


@pytest.fixture(scope="module")
def retrievers(conn):
    ingest(conn)
    return {"memory": MemoryRetriever(), "postgres": PgRetriever(conn)}


def test_embedding_is_deterministic_normalised_and_roughly_topical() -> None:
    e = HashEmbedder()
    a = e.embed("database connection pool exhausted")
    assert a == e.embed("database connection pool exhausted")
    assert math.isclose(math.sqrt(sum(x * x for x in a)), 1.0, rel_tol=1e-6)
    near = cosine(a, e.embed("the connection pool for the database is full"))
    far = cosine(a, e.embed("quarterly marketing newsletter design"))
    assert near > far + 0.2
    assert len(a) == 768


def test_corpus_is_synthetic_and_covers_every_category() -> None:
    assert {d.id for d in CORPUS} >= set(EXPECTED_DOC.values())
    assert any(d.status == "stale" for d in CORPUS)
    assert all(len(d.sections) >= 2 for d in CORPUS)


@pytest.mark.parametrize("kind", ["memory", "postgres"])
@pytest.mark.parametrize("category", list(QUERIES))
def test_the_right_runbook_ranks_first(retrievers, kind: str, category: str) -> None:
    hits = retrievers[kind].search(QUERIES[category], services=SERVICES.get(category, ["checkout"]), k=4)
    assert hits, "nothing retrieved"
    assert hits[0].document_id == EXPECTED_DOC[category], [h.document_id for h in hits]


@pytest.mark.parametrize("kind", ["memory", "postgres"])
def test_passages_carry_document_heading_and_id(retrievers, kind: str) -> None:
    p = retrievers[kind].search(QUERIES["db_pool_exhaustion"], services=["checkout"], k=1)[0]
    assert p.id.startswith("chunk:") and p.title and p.heading and p.text and p.document_id


@pytest.mark.parametrize("kind", ["memory", "postgres"])
def test_a_stale_document_is_flagged_and_ranked_below_its_replacement(retrievers, kind: str) -> None:
    hits = retrievers[kind].search("roll back checkout release deploy procedure", services=["checkout"], k=6)
    ids = [h.document_id for h in hits]
    assert "rb-checkout-rollback" in ids and "rb-checkout-rollback-legacy" in ids
    assert ids.index("rb-checkout-rollback") < ids.index("rb-checkout-rollback-legacy")
    legacy = next(h for h in hits if h.document_id == "rb-checkout-rollback-legacy")
    assert legacy.stale and legacy.superseded_by == "rb-checkout-rollback"


@pytest.mark.parametrize("kind", ["memory", "postgres"])
def test_service_filter_keeps_other_services_runbooks_out(retrievers, kind: str) -> None:
    hits = retrievers[kind].search("database connection pool saturated", services=["payments"], k=6)
    assert all(h.document_id != "rb-checkout-db-pool" for h in hits)


@pytest.mark.parametrize("kind", ["memory", "postgres"])
def test_nonsense_retrieves_nothing_instead_of_a_confident_wrong_answer(retrievers, kind: str) -> None:
    assert retrievers[kind].search("zzqx plorb wibble", services=["checkout"], k=4) == []

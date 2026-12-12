"""Hybrid retrieval: vector similarity, IDF-weighted keyword match, service filter, staleness handling.

Vector similarity comes from pgvector in Postgres (or plain cosine in memory). Keyword scoring is
shared Python so both retrievers rank identically: a term that appears in few chunks counts for
more than one that appears in most. The corpus is small, so ranking in code is simpler than
tuning database full-text weights and keeps results explainable.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.rag.corpus import CORPUS
from app.rag.embed import Embedder, HashEmbedder, cosine, tokens

W_VECTOR, W_KEYWORD = 0.6, 0.4
STALE_PENALTY = 0.6  # stale documents stay visible, flagged, but rank below current ones
MIN_SCORE = 0.12  # below this nothing relevant was found; return nothing rather than a wrong answer


class Passage(BaseModel):
    id: str
    document_id: str
    title: str
    kind: str
    heading: str
    text: str
    score: float
    stale: bool
    superseded_by: str | None = None


class Retriever(Protocol):
    def search(self, query: str, services: Sequence[str] | None, k: int = 4) -> list[Passage]: ...


def _rank(rows: list[dict], query: str, k: int) -> list[Passage]:
    qt = set(tokens(query))
    if not rows or not qt:
        return []
    n = len(rows)
    for r in rows:
        r["terms"] = set(tokens(f"{r['title']} {r['heading']} {r['text']}"))
    idf = {t: math.log(1 + n / (1 + sum(t in r["terms"] for r in rows))) for t in qt}
    total = sum(idf.values()) or 1.0
    out = []
    for r in rows:
        kw = sum(idf[t] for t in qt & r["terms"]) / total
        vec = max(r["vec"], 0.0)
        if kw == 0 and vec < 0.2:
            continue
        stale = r["status"] == "stale"
        score = (W_VECTOR * vec + W_KEYWORD * kw) * (STALE_PENALTY if stale else 1.0)
        if score < MIN_SCORE:
            continue
        out.append(
            Passage(
                id=r["id"],
                document_id=r["document_id"],
                title=r["title"],
                kind=r["kind"],
                heading=r["heading"],
                text=r["text"],
                score=round(score, 4),
                stale=stale,
                superseded_by=r["superseded_by"],
            )
        )
    out.sort(key=lambda p: (-p.score, p.id))
    return out[:k]


def _eligible(service: str | None, services: Sequence[str] | None) -> bool:
    return service is None or services is None or service in services


class MemoryRetriever:
    def __init__(self, embedder: Embedder | None = None) -> None:
        self.e = embedder or HashEmbedder()
        self.rows = [
            {
                "id": f"chunk:{d.id}:{i}",
                "document_id": d.id,
                "title": d.title,
                "kind": d.kind,
                "service": d.service,
                "heading": h,
                "text": t,
                "status": d.status,
                "superseded_by": d.superseded_by,
                "vector": self.e.embed(f"{d.title} {h} {t}"),
            }
            for d in CORPUS
            for i, (h, t) in enumerate(d.sections)
        ]

    def search(self, query: str, services: Sequence[str] | None, k: int = 4) -> list[Passage]:
        q = self.e.embed(query)
        rows = [{**r, "vec": cosine(q, r["vector"])} for r in self.rows if _eligible(r["service"], services)]
        return _rank(rows, query, k)


class PgRetriever:
    def __init__(self, conn: psycopg.Connection, embedder: Embedder | None = None) -> None:
        self.conn, self.e = conn, embedder or HashEmbedder()

    def search(self, query: str, services: Sequence[str] | None, k: int = 4) -> list[Passage]:
        vec = "[" + ",".join(f"{x:.6f}" for x in self.e.embed(query)) + "]"
        with self.conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SELECT c.id, d.id AS document_id, d.title, d.kind, d.status, d.superseded_by, c.heading, c.text,"
                " 1 - (c.embedding <=> %s::vector) AS vec"
                " FROM chunks c JOIN documents d ON d.id = c.document_id"
                " WHERE d.service IS NULL OR %s::text[] IS NULL OR d.service = ANY(%s::text[])",
                (
                    vec,
                    list(services) if services is not None else None,
                    list(services) if services is not None else None,
                ),
            )
            rows = cur.fetchall()
        return _rank(rows, query, k)

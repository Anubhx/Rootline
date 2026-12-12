from __future__ import annotations

import psycopg

from app.rag.corpus import CORPUS
from app.rag.embed import Embedder, HashEmbedder


def ingest(conn: psycopg.Connection, embedder: Embedder | None = None) -> int:
    """Idempotent: replaces the whole corpus."""
    e = embedder or HashEmbedder()
    n = 0
    with conn.transaction():
        conn.execute("DELETE FROM chunks")
        conn.execute("DELETE FROM documents")
        for d in CORPUS:
            conn.execute(
                "INSERT INTO documents (id, service, title, kind, updated_on, status, superseded_by)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (d.id, d.service, d.title, d.kind, d.updated_on, d.status, d.superseded_by),
            )
            for i, (heading, text) in enumerate(d.sections):
                vec = "[" + ",".join(f"{x:.6f}" for x in e.embed(f"{d.title} {heading} {text}")) + "]"
                conn.execute(
                    "INSERT INTO chunks (id, document_id, service, heading, text, embedding, ord)"
                    " VALUES (%s,%s,%s,%s,%s,%s::vector,%s)",
                    (f"chunk:{d.id}:{i}", d.id, d.service, heading, text, vec, i),
                )
                n += 1
    return n

"""Response cache keyed by hash(model, prompt, schema). Also the format of recorded runs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Protocol


def cache_key(model: str, prompt: str, schema: dict[str, Any]) -> str:
    blob = json.dumps(
        {"model": model, "prompt": prompt, "schema": schema}, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(blob.encode()).hexdigest()


class Cache(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, model: str, response: str) -> None: ...


class MemoryCache:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.data.get(key)

    def set(self, key: str, model: str, response: str) -> None:
        self.data[key] = response


class FileCache:
    """One JSON file per answer. Committed recordings live in this format."""

    def __init__(self, directory: Path) -> None:
        self.dir = directory
        self.dir.mkdir(parents=True, exist_ok=True)

    def get(self, key: str) -> str | None:
        p = self.dir / f"{key}.json"
        return json.loads(p.read_text())["response"] if p.exists() else None

    def set(self, key: str, model: str, response: str) -> None:
        (self.dir / f"{key}.json").write_text(json.dumps({"model": model, "response": response}))


class PgCache:
    """The llm_cache table. `conn` must be an autocommit psycopg connection."""

    def __init__(self, conn: Any) -> None:
        self.conn = conn

    def get(self, key: str) -> str | None:
        row = self.conn.execute("SELECT response FROM llm_cache WHERE hash=%s", (key,)).fetchone()
        return json.dumps(row[0]) if row else None

    def set(self, key: str, model: str, response: str) -> None:
        self.conn.execute(
            "INSERT INTO llm_cache (hash, model, response) VALUES (%s,%s,%s::jsonb) ON CONFLICT DO NOTHING",
            (key, model, response),
        )

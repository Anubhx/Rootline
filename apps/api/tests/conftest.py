from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import datetime

import psycopg
import pytest

from app.config import get_settings
from app.domain import Scenario
from app.migrate import migrate
from app.scenarios import generate
from app.seed import seed_scenario
from app.store import InMemoryStore
from app.tools.gateway import ToolGateway


@pytest.fixture
def bad_deploy() -> Scenario:
    return generate("bad_deploy")


@pytest.fixture
def gateway(bad_deploy: Scenario) -> ToolGateway:
    return ToolGateway(InMemoryStore(bad_deploy))


def window(s: Scenario) -> dict[str, datetime]:
    return {"start": s.alert.fired_at.replace(hour=13, minute=45), "end": s.alert.fired_at}


@pytest.fixture(scope="session")
def conn() -> Iterator[psycopg.Connection]:
    """Real Postgres, migrated and seeded. Skips locally if absent; the gate and CI forbid skipping."""
    try:
        c = psycopg.connect(get_settings().database_url, autocommit=True, connect_timeout=2)
    except psycopg.OperationalError:
        if os.environ.get("ROOTLINE_REQUIRE_DB") == "1":
            raise
        pytest.skip("Postgres not reachable (start it with docker compose up -d db)")
    migrate(c)
    for slug in ("bad_deploy", "missing_telemetry"):
        seed_scenario(c, generate(slug))
    yield c
    c.close()

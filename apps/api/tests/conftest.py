from __future__ import annotations

from datetime import datetime

import pytest

from app.domain import Scenario
from app.scenarios import generate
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

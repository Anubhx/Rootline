from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.export_replay import export_all, export_scenario
from app.scenarios import SCENARIO_SLUGS

COMMITTED = Path(__file__).resolve().parents[2] / "web" / "data" / "replay"


def test_committed_fixtures_match_what_the_code_produces(tmp_path) -> None:
    """If this fails, the pipeline changed: run `python -m app.export_replay` and commit the result."""
    export_all(tmp_path)
    names = sorted(p.name for p in tmp_path.glob("*.json"))
    assert names == sorted(p.name for p in COMMITTED.glob("*.json")), "fixture set differs"
    for name in names:
        assert (tmp_path / name).read_text() == (COMMITTED / name).read_text(), f"{name} is stale"


@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_a_fixture_never_ships_the_ground_truth(slug: str) -> None:
    blob = json.dumps(export_scenario(slug))
    assert "cause_category" not in blob and "key_record_ids" not in blob and "misleading_record_ids" not in blob


@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_every_cited_id_can_be_opened(slug: str) -> None:
    f = export_scenario(slug)
    inv = f["investigation"]
    cited = {i for sec in ("facts", "interpretation", "actions") for c in inv["report"][sec] for i in c["evidence_ids"]}
    cited |= {i for e in inv["timeline"] for i in e["evidence_ids"]}
    cited |= {i for r in inv["ruled_out"] for i in r["evidence_ids"]}
    missing = cited - set(f["evidence"])
    assert not missing, sorted(missing)[:5]


@pytest.mark.parametrize("slug", SCENARIO_SLUGS)
def test_fixtures_are_small_enough_to_ship(slug: str) -> None:
    assert len(json.dumps(export_scenario(slug))) < 250_000


def test_the_index_lists_all_eight_in_order() -> None:
    idx = json.loads((COMMITTED / "index.json").read_text())
    assert [i["slug"] for i in idx] == list(SCENARIO_SLUGS)
    assert all({"severity", "service", "title", "summary", "started_at", "result"} <= set(i) for i in idx)


def test_the_inconclusive_scenario_is_marked_so_in_the_index() -> None:
    idx = {i["slug"]: i for i in json.loads((COMMITTED / "index.json").read_text())}
    assert idx["missing_telemetry"]["result"]["status"] == "inconclusive"
    assert idx["bad_deploy"]["result"]["status"] == "conclusive"

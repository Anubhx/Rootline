"""Exports recorded investigations as static JSON for the web demo.

The public demo (Vercel) has no database and no API. It replays these files. They are produced
by the real pipeline (offline mode, no model), so the replay shows what the code actually
concluded, not a hand-written story. A test fails if the committed files drift from the code.

    python -m app.export_replay [output_dir]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import investigate
from app.domain import Scenario
from app.rag.search import MemoryRetriever
from app.scenarios import SCENARIO_SLUGS, generate

DEFAULT_OUT = Path(__file__).resolve().parents[2] / "web" / "data" / "replay"
RESOURCE = {
    "db_pool_exhaustion": ("db_pool_in_use",),
    "memory_leak": ("memory_mb",),
    "queue_backlog": ("queue_depth", "enqueued_per_min", "processed_per_min"),
}
UNITS = {
    "error_rate": "ratio",
    "latency_p95_ms": "ms",
    "memory_mb": "MB",
    "db_pool_in_use": "connections",
    "queue_depth": "messages",
    "enqueued_per_min": "per minute",
    "processed_per_min": "per minute",
}


def _iso(d: datetime) -> str:
    return d.isoformat().replace("+00:00", "Z")


def _series(s: Scenario) -> list[dict[str, Any]]:
    svc = next(x for x in s.services if x.name == s.alert.service)
    wanted: list[tuple[str, str]] = [(svc.name, "error_rate"), (svc.name, "latency_p95_ms")]
    wanted += [(svc.name, m) for m in RESOURCE.get(s.truth.cause_category, ())]
    wanted += [(d, "error_rate") for d in svc.dependencies]
    out = []
    for service, metric in dict.fromkeys(wanted):
        pts = sorted(
            (m for m in s.metrics if m.service == service and m.metric == metric and m.ts <= s.alert.fired_at),
            key=lambda m: m.ts,
        )
        if pts:  # missing telemetry simply has fewer points, and the chart shows the gap
            out.append(
                {
                    "service": service,
                    "metric": metric,
                    "unit": UNITS.get(metric, ""),
                    "points": [[_iso(p.ts), round(p.value, 4)] for p in pts],
                }
            )
    return out


def _changes(s: Scenario) -> list[dict[str, Any]]:
    commits = {c.sha: c for c in s.commits}
    out = []
    for d in sorted(s.deployments, key=lambda d: d.ts):
        c = commits.get(d.commit_sha)
        out.append(
            {
                "id": d.id,
                "service": d.service,
                "ts": _iso(d.ts),
                "version": d.version,
                "kind": d.kind,
                "commit": {"sha": c.sha, "author": c.author, "message": c.message, "files": list(c.files)}
                if c
                else None,
            }
        )
    return out


def export_scenario(slug: str) -> dict[str, Any]:
    s = generate(slug)
    st = investigate(s, retriever=MemoryRetriever(), checkpointer=InMemorySaver(), thread_id=f"replay-{slug}")
    inv = {
        k: st[k]
        for k in (
            "mode",
            "finding",
            "decision",
            "ruled_out",
            "timeline",
            "hypotheses",
            "report",
            "passages",
            "events",
            "llm",
            "tool_audit",
            "tool_calls_used",
            "blind",
        )
    }
    need: set[str] = set()
    for sec in ("facts", "interpretation", "actions"):
        for c in inv["report"][sec]:
            need |= set(c["evidence_ids"])
    for e in inv["timeline"]:
        need |= set(e["evidence_ids"])
    for r in inv["ruled_out"]:
        need |= set(r["evidence_ids"])
    for h in inv["hypotheses"]:
        need |= set(h["supporting_ids"]) | set(h["contradicting_ids"])
    need |= {p["id"] for p in inv["passages"]}
    inv["status"] = "awaiting_approval" if any(a["requires_approval"] for a in inv["report"]["actions"]) else "complete"
    return {
        "slug": s.slug,
        "number": s.number,
        "title": s.title,
        "incident": {
            "id": f"inc:{s.slug}",
            "service": s.alert.service,
            "severity": s.alert.severity,
            "started_at": _iso(s.alert.fired_at),
            "summary": s.alert.summary,
            "alert": {"id": s.alert.id, "metric": s.alert.metric, "threshold": s.alert.threshold},
        },
        "window": {"start": _iso(s.window_start), "end": _iso(s.alert.fired_at)},
        "services": [{"name": x.name, "owner": x.owner, "dependencies": list(x.dependencies)} for x in s.services],
        "changes": _changes(s),
        "series": _series(s),
        "investigation": inv,
        "evidence": {k: v for k, v in sorted(st["records"].items()) if k in need},
    }


def export_all(out: Path = DEFAULT_OUT) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for slug in SCENARIO_SLUGS:
        f = export_scenario(slug)
        (out / f"{slug}.json").write_text(json.dumps(f, indent=1, sort_keys=True) + "\n")
        r = f["investigation"]["report"]
        index.append(
            {
                "slug": slug,
                "number": f["number"],
                "title": f["title"],
                "service": f["incident"]["service"],
                "severity": f["incident"]["severity"],
                "summary": f["incident"]["summary"],
                "started_at": f["incident"]["started_at"],
                "result": {
                    "status": r["status"],
                    "category": r["category"],
                    "confidence": f["investigation"]["decision"]["confidence"],
                },
            }
        )
    (out / "index.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
    return [i["slug"] for i in index]


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    print("exported:", ", ".join(export_all(target)), "->", target)

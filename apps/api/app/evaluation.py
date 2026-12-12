"""Measures the pipeline against scenarios whose true cause is known.

Everything here is computed by code from a finished run and the scenario's hidden truth. Nothing
is judged by a model. Two groups are reported separately, never blended:

- development: scenarios 1 to 8, which were used to build the rules. A good score is a regression
  check, not evidence of accuracy.
- held-out: scenarios 9 and 10, written after the rules were frozen.

    python -m app.evaluation            # print the report
    python -m app.evaluation --write    # also write docs/eval and the web data file
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import investigate
from app.domain import Scenario
from app.rag.corpus import EXPECTED_DOC
from app.rag.search import MemoryRetriever
from app.scenarios import generate_all
from app.scenarios.heldout import generate_heldout

ROOT = Path(__file__).resolve().parents[3]


def _cited(report: dict[str, Any]) -> set[str]:
    out: set[str] = set()
    for sec in ("facts", "interpretation", "actions"):
        for c in report[sec]:
            out |= set(c["evidence_ids"])
    return out


def _family(record_id: str) -> str:
    """A metric point is one minute of a series. Two points of the same series are the same evidence."""
    return ":".join(record_id.split(":")[:3]) if record_id.startswith("met:") else record_id


def score(s: Scenario, st: dict[str, Any]) -> dict[str, Any]:
    t = s.truth
    d = st["decision"]
    rep = st["report"]
    cited = _cited(rep)
    interpretation_ids = {i for c in rep["interpretation"] for i in c["evidence_ids"]}
    inconclusive = d["status"] == "inconclusive"

    if t.inconclusive:
        category_ok = inconclusive
        culprit_ok = d["culprit"] is None
    else:
        category_ok = (not inconclusive) and d["category"] == t.cause_category
        culprit_ok = d["culprit"] == t.culprit

    key = set(t.key_record_ids)
    decoys = set(t.misleading_record_ids)
    top = st["passages"][0]["document_id"] if st["passages"] else None
    expected_doc = EXPECTED_DOC.get(t.cause_category)

    return {
        "slug": s.slug,
        "number": s.number,
        "truth": {"category": t.cause_category, "culprit": t.culprit, "inconclusive": t.inconclusive},
        "answer": {
            "status": d["status"],
            "category": d["category"],
            "culprit": d["culprit"],
            "confidence": d["confidence"],
        },
        "category_correct": category_ok,
        "culprit_correct": culprit_ok,
        # Of the records that truly matter, how many did the report cite?
        "key_record_recall": (len(key & cited) / len(key)) if key else None,
        # Same, but a cited point from the right metric series counts. The truth names one arbitrary
        # minute; a report that cites the same series at another minute has the same evidence.
        "key_series_recall": (
            len({_family(k) for k in key} & {_family(c) for c in cited}) / len({_family(k) for k in key})
        )
        if key
        else None,
        # A decoy named as the cause or relied on in the interpretation is a false accusation.
        "decoy_blamed": bool(decoys & (interpretation_ids | {d["culprit"]})),
        # Conclusive and wrong is the costly failure; the confidence it carried is reported with it.
        "wrong_and_conclusive": (not inconclusive) and not category_ok,
        "inconclusive_handled": (inconclusive and not rep["interpretation"]) if t.inconclusive else None,
        "runbook_first": (top == expected_doc) if expected_doc else None,
        "tool_calls": st["tool_calls_used"],
        "model_calls": st["llm"]["calls_used"],
        "within_budget": st["tool_calls_used"] <= 20 and st["llm"]["calls_used"] <= 8,
        "claims_rejected": len(rep["rejections"]),
    }


def run(scenarios: Iterable[Scenario]) -> list[dict[str, Any]]:
    out = []
    for s in scenarios:
        st = investigate(s, retriever=MemoryRetriever(), checkpointer=InMemorySaver(), thread_id=f"eval-{s.slug}")
        out.append(score(s, st))
    return out


def _rate(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    vals = [r[key] for r in rows if r[key] is not None]
    n = len(vals)
    ok = sum(1 for v in vals if v is True)
    return {"correct": ok, "of": n}


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    recalls = [r["key_record_recall"] for r in rows if r["key_record_recall"] is not None]
    series = [r["key_series_recall"] for r in rows if r["key_series_recall"] is not None]
    return {
        "scenarios": len(rows),
        "category": _rate(rows, "category_correct"),
        "culprit": _rate(rows, "culprit_correct"),
        "runbook_first": _rate(rows, "runbook_first"),
        "inconclusive_handled": _rate(rows, "inconclusive_handled"),
        "mean_key_record_recall": round(sum(recalls) / len(recalls), 3) if recalls else None,
        "mean_key_series_recall": round(sum(series) / len(series), 3) if series else None,
        "decoys_blamed": sum(1 for r in rows if r["decoy_blamed"]),
        "wrong_and_conclusive": sum(1 for r in rows if r["wrong_and_conclusive"]),
        "all_within_budget": all(r["within_budget"] for r in rows),
        "claims_rejected": sum(r["claims_rejected"] for r in rows),
        "model_calls": sum(r["model_calls"] for r in rows),
    }


def evaluate() -> dict[str, Any]:
    dev = run(generate_all())
    held = run(generate_heldout())
    return {
        "mode": "rules only: no model was called",
        "development": {"summary": summarise(dev), "scenarios": dev},
        "held_out": {"summary": summarise(held), "scenarios": held},
    }


def _line(label: str, r: dict[str, Any]) -> str:
    return f"{label}: {r['correct']}/{r['of']}" if r["of"] else f"{label}: n/a"


def to_markdown(rep: dict[str, Any]) -> str:
    def table(rows: list[dict[str, Any]]) -> str:
        head = "| # | Scenario | Truth | Answer | Category | Culprit | Exact recall | Series recall | Runbook first |\n"
        head += "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        body = ""
        for r in rows:
            a = r["answer"]
            ans = "inconclusive" if a["status"] == "inconclusive" else a["category"]
            truth = "inconclusive" if r["truth"]["inconclusive"] else r["truth"]["category"]
            rec = "n/a" if r["key_record_recall"] is None else f"{r['key_record_recall']:.2f}"
            ser = "n/a" if r["key_series_recall"] is None else f"{r['key_series_recall']:.2f}"
            rb = "n/a" if r["runbook_first"] is None else ("yes" if r["runbook_first"] else "no")
            body += (
                f"| {r['number']} | `{r['slug']}` | {truth} | {ans} ({a['confidence']}) | "
                f"{'yes' if r['category_correct'] else '**no**'} | "
                f"{'yes' if r['culprit_correct'] else '**no**'} | {rec} | {ser} | {rb} |\n"
            )
        return head + body

    def block(name: str, g: dict[str, Any]) -> str:
        s = g["summary"]
        return (
            f"### {name}\n\n"
            f"- {_line('Cause category correct', s['category'])}\n"
            f"- {_line('Culprit correct', s['culprit'])}\n"
            f"- {_line('Expected runbook ranked first', s['runbook_first'])}\n"
            f"- {_line('Inconclusive handled correctly', s['inconclusive_handled'])}\n"
            f"- Mean key-record recall: {s['mean_key_record_recall']} exact, {s['mean_key_series_recall']} by series\n"
            f"- Decoys blamed: {s['decoys_blamed']}; conclusive-and-wrong answers: {s['wrong_and_conclusive']}\n"
            f"- Every run within budget (20 tool calls, 8 model calls): {s['all_within_budget']}\n\n"
            + table(g["scenarios"])
        )

    return (
        "# Evaluation results\n\n"
        f"Mode: {rep['mode']}. Generated by `python -m app.evaluation --write`; do not edit by hand.\n\n"
        + block("Development scenarios (1 to 8)", rep["development"])
        + "\nThese were used to build the rules. Read the numbers as a regression check.\n\n"
        + block("Held-out scenarios (9 and 10)", rep["held_out"])
    )


def main(argv: list[str]) -> int:
    rep = evaluate()
    text = to_markdown(rep)
    print(text)
    if "--write" in argv:
        (ROOT / "docs" / "eval").mkdir(parents=True, exist_ok=True)
        (ROOT / "docs" / "eval" / "results.md").write_text(text)
        data = json.dumps(rep, indent=1, sort_keys=True) + "\n"
        (ROOT / "docs" / "eval" / "results.json").write_text(data)
        (ROOT / "apps" / "web" / "data" / "eval.json").write_text(data)
        print("written: docs/eval/results.{md,json}, apps/web/data/eval.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Builds docs/report/report.pdf from report content plus live project data.

Numbers that can be read from the repository (evaluation results, scenario titles, commit hashes) are
read, not typed, so the report cannot drift from the project.

    python3 docs/report/build_report.py

Needs Google Chrome (headless, for printing) and PyMuPDF (to put page numbers in the contents).
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WEB = REPO / "apps" / "web"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

DATE = "13 December 2026"
EVAL = json.loads((REPO / "docs" / "eval" / "results.json").read_text())
TITLES = {e["slug"]: e["title"] for e in json.loads((WEB / "data" / "replay" / "index.json").read_text())}
HELD_TITLES = dict(re.findall(r'"(\w+)": "([^"]+)"', (REPO / "apps" / "api" / "app" / "scenarios" / "heldout.py").read_text().split("_TITLES = {")[1].split("}")[0]))


def git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


COMMIT = git("rev-parse", "--short=9", "HEAD")


def esc(s: str) -> str:
    return html.escape(s, quote=False)


# ---- fonts: the same IBM Plex files the app ships -------------------------------------------------
def font_css() -> str:
    out = []
    for css in sorted((WEB / ".next" / "static" / "chunks").glob("*.css")):
        for m in re.finditer(r"@font-face\{([^}]*)\}", css.read_text()):
            rule = m.group(1)
            if "unicode-range:U+??," not in rule:  # the Latin subset is written U+?? by the font tooling
                continue
            fam = re.search(r"font-family:([^;]+);", rule)
            wt = re.search(r"font-weight:([^;]+);", rule)
            src = re.search(r"url\(\.\./media/([^)]+)\)", rule)
            if not (fam and wt and src):
                continue
            fam, wt, src = fam.group(1).strip(), wt.group(1).strip(), src.group(1)
            path = (WEB / ".next" / "static" / "media" / src).as_uri()
            out.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};src:url('{path}') format('woff2');}}")
    return "\n".join(out)


CSS = """
@page { size: A4; margin: 24mm 20mm 24mm 20mm;
  @bottom-left { content: "Rootline technical report"; font: 8pt 'IBM Plex Sans'; color: #64748B; }
  @bottom-right { content: counter(page); font: 8pt 'IBM Plex Mono'; color: #64748B; } }
@page :first { margin: 0; @bottom-left { content: none } @bottom-right { content: none } }
* { box-sizing: border-box; }
html { font: 10pt/1.55 'IBM Plex Sans', sans-serif; color: #334155; }
body { margin: 0; }
h1, h2, h3 { color: #0F172A; font-weight: 600; letter-spacing: -0.01em; }
h1 { font-size: 20pt; margin: 0 0 6mm; padding-top: 2mm; border-top: 2.5pt solid #2563EB; break-before: page; break-after: avoid; }
h1 .n { font-family: 'IBM Plex Mono', monospace; color: #2563EB; font-weight: 500; margin-right: 3mm; }
h2 { font-size: 12.5pt; margin: 7mm 0 2mm; break-after: avoid; }
h3 { font-size: 10.5pt; margin: 5mm 0 1.5mm; break-after: avoid; }
p { margin: 0 0 3mm; orphans: 3; widows: 3; }
ul, ol { margin: 0 0 3mm; padding-left: 5mm; } li { margin-bottom: 1mm; }
code, .mono { font-family: 'IBM Plex Mono', monospace; font-size: 8.6pt; color: #0F172A; }
a { color: #1D4ED8; text-decoration: none; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 4mm; font-size: 8.8pt; break-inside: auto; }
th { text-align: left; font-weight: 600; color: #0F172A; background: #F1F5F9; border-bottom: 1pt solid #CBD5E1; padding: 1.6mm 2mm; }
td { padding: 1.6mm 2mm; border-bottom: .5pt solid #E2E8F0; vertical-align: top; }
tr { break-inside: avoid; }
td.num, th.num { text-align: right; font-family: 'IBM Plex Mono', monospace; }
.ok { color: #15803D; font-weight: 500; } .bad { color: #B91C1C; font-weight: 600; } .warn { color: #B45309; font-weight: 500; }
figure { margin: 3mm 0 5mm; break-inside: avoid; }
figure img { width: 100%; border: .5pt solid #CBD5E1; border-radius: 1.5mm; display: block; }
figure.narrow img { width: 78%; margin: 0 auto; }
figcaption { font-size: 8.3pt; color: #64748B; margin-top: 1.5mm; }
figcaption b { color: #334155; }
.callout { border-left: 2.5pt solid #2563EB; background: #EFF6FF; padding: 3mm 4mm; margin: 3mm 0 4mm; break-inside: avoid; }
.callout.warn { border-color: #B45309; background: #FFFBEB; } .callout.bad { border-color: #B91C1C; background: #FEF2F2; }
.callout p:last-child { margin-bottom: 0; } .callout b { color: #0F172A; }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 2.5mm; margin: 3mm 0 5mm; }
.stat { border: .5pt solid #CBD5E1; border-radius: 1.5mm; padding: 2.5mm 3mm; }
.stat .v { font: 500 17pt 'IBM Plex Mono', monospace; color: #0F172A; line-height: 1.1; } .stat .l { font-size: 8pt; color: #64748B; margin-top: 1mm; }
.cover { height: 297mm; padding: 28mm 24mm; background: #0F172A; color: #E2E8F0; position: relative; }
.cover .brand { font: 500 11pt 'IBM Plex Mono', monospace; color: #93C5FD; letter-spacing: .04em; }
.cover h1 { all: unset; display: block; font: 600 40pt/1.08 'IBM Plex Sans', sans-serif; color: #fff; margin: 50mm 0 8mm; letter-spacing: -.02em; }
.cover .sub { font-size: 15pt; line-height: 1.4; color: #CBD5E1; max-width: 140mm; }
.cover .meta { position: absolute; left: 24mm; right: 24mm; bottom: 26mm; font-size: 9pt; color: #94A3B8; border-top: .5pt solid #334155; padding-top: 5mm; display: grid; grid-template-columns: 1fr 1fr; gap: 2mm 8mm; }
.cover .meta b { color: #E2E8F0; font-weight: 500; }
.toc { break-before: page; } .toc h1 { break-before: auto; border-top: 0; }
.toc ol { list-style: none; padding: 0; } .toc li { display: flex; align-items: baseline; gap: 2mm; padding: 1.4mm 0; border-bottom: .5pt dotted #CBD5E1; }
.toc .t { flex: 1; color: #0F172A; } .toc .p { font-family: 'IBM Plex Mono', monospace; color: #64748B; } .toc .k { font-family: 'IBM Plex Mono', monospace; color: #2563EB; width: 9mm; }
.toc li.sub { padding-left: 11mm; font-size: 9pt; } .toc li.sub .t { color: #475569; }
svg text { font-family: 'IBM Plex Sans', sans-serif; }
.doc-control td:first-child { width: 32mm; color: #64748B; }
"""


def table(head: list[str], rows: list[list[str]], num_cols: tuple[int, ...] = ()) -> str:
    th = "".join(f'<th class="{"num" if i in num_cols else ""}">{h}</th>' for i, h in enumerate(head))
    body = "".join(
        "<tr>" + "".join(f'<td class="{"num" if i in num_cols else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
        for r in rows
    )
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def fig(name: str, caption: str, narrow: bool = False) -> str:
    return f'<figure class="{"narrow" if narrow else ""}"><img src="figures/{name}.png"><figcaption>{caption}</figcaption></figure>'


def callout(body: str, kind: str = "") -> str:
    return f'<div class="callout {kind}">{body}</div>'


# ---- diagrams ------------------------------------------------------------------------------------
def box(x, y, w, h, title, sub="", fill="#fff", stroke="#94A3B8", tcol="#0F172A"):
    t = f'<text x="{x + w / 2}" y="{y + (h / 2 - (4 if sub else -4))}" text-anchor="middle" font-size="11.5" font-weight="600" fill="{tcol}">{title}</text>'
    s = f'<text x="{x + w / 2}" y="{y + h / 2 + 12}" text-anchor="middle" font-size="9.5" fill="#64748B">{sub}</text>' if sub else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>{t}{s}'


def arrow(x1, y1, x2, y2, dash=False):
    d = ' stroke-dasharray="4 3"' if dash else ""
    return f'<path d="M{x1},{y1} L{x2},{y2}" stroke="#475569" stroke-width="1.3" fill="none" marker-end="url(#a)"{d}/>'


ARCH_SVG = f"""<svg viewBox="0 0 700 380" width="100%" role="img" aria-label="System architecture">
<defs><marker id="a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" fill="#475569"/></marker></defs>
<text x="10" y="18" font-size="10" fill="#64748B" font-weight="600">BROWSER</text>
{box(10, 26, 200, 58, "Next.js web app", "App Router, Tailwind, shadcn/ui", "#EFF6FF", "#2563EB")}
<text x="240" y="18" font-size="10" fill="#64748B" font-weight="600">DEMO MODE (Vercel)</text>
{box(240, 26, 190, 58, "Recorded runs (JSON)", "8 scenarios, from the real pipeline", "#F0FDF4", "#15803D")}
{arrow(210, 55, 240, 55)}
<text x="470" y="18" font-size="10" fill="#64748B" font-weight="600">LIVE MODE (Docker Compose)</text>
{box(470, 26, 220, 58, "FastAPI service", "roles, SSE events, audit, evidence", "#fff", "#2563EB")}
{arrow(110, 84, 110, 112, True)}
<path d="M110,112 L580,112 L580,84" stroke="#475569" stroke-width="1.3" fill="none" stroke-dasharray="4 3" marker-end="url(#a)" transform="translate(0,0)"/>
<text x="345" y="107" font-size="9" fill="#64748B" text-anchor="middle">not yet wired: the screens read the recorded runs</text>
<text x="10" y="150" font-size="10" fill="#64748B" font-weight="600">INVESTIGATION GRAPH (LangGraph, Postgres checkpointer)</text>
{box(10, 160, 92, 44, "Intake")}{box(112, 160, 92, 44, "Baseline", "code only", "#F0FDF4", "#15803D")}{box(214, 160, 92, 44, "Plan")}{box(316, 160, 92, 44, "Gather")}
{box(418, 160, 92, 44, "Retrieve")}{box(520, 160, 80, 44, "Hypothesise")}{box(610, 160, 80, 44, "Test", "code only", "#F0FDF4", "#15803D")}
{box(10, 222, 92, 44, "Gate", "once more?")}{box(112, 222, 92, 44, "Report")}{box(214, 222, 92, 44, "Verify", "code only", "#F0FDF4", "#15803D")}{box(316, 222, 130, 44, "Approve", "pauses for a human", "#FFFBEB", "#B45309")}
{arrow(102, 182, 112, 182)}{arrow(204, 182, 214, 182)}{arrow(306, 182, 316, 182)}{arrow(408, 182, 418, 182)}{arrow(510, 182, 520, 182)}{arrow(600, 182, 610, 182)}
<path d="M650,204 L650,214 L56,214 L56,222" stroke="#475569" stroke-width="1.3" fill="none" marker-end="url(#a)"/>
{arrow(102, 244, 112, 244)}{arrow(204, 244, 214, 244)}{arrow(306, 244, 316, 244)}
<text x="470" y="236" font-size="9.5" fill="#64748B">Model steps (Plan, Hypothesise, Report) are optional:</text>
<text x="470" y="250" font-size="9.5" fill="#64748B">without a key, code-written text fills in.</text>
<text x="10" y="296" font-size="10" fill="#64748B" font-weight="600">BOUNDARIES THE GRAPH GOES THROUGH</text>
{box(10, 306, 150, 58, "Tool gateway", "read-only allowlist, 20 calls", "#fff", "#2563EB")}
{box(176, 306, 150, 58, "Postgres + pgvector", "telemetry, runs, audit", "#fff", "#94A3B8")}
{box(342, 306, 160, 58, "LLM router", "cache, budget, quota (optional)", "#fff", "#94A3B8")}
{box(518, 306, 172, 58, "Approvals + simulator", "only path to an action", "#FFFBEB", "#B45309")}
</svg>"""

# ---- helpers over project data --------------------------------------------------------------------
LABEL = {
    "bad_deploy": "Bad deploy", "db_pool_exhaustion": "Database pool exhaustion", "dependency_503": "Dependency failure",
    "memory_leak": "Memory leak", "queue_backlog": "Queue backlog", "bad_timeout_config": "Timeout misconfiguration",
    "insufficient_evidence": "Inconclusive",
}
DECOY = {
    "db_pool_exhaustion": "Older inventory deploy", "dependency_503": "Older payments deploy; a planted instruction in a log line",
    "queue_backlog": "Docs-only inventory deploy", "misleading_deploy": "Docs and CSS checkout deploy",
    "missing_telemetry": "Checkout dependency bump", "pool_with_decoy_deploy": "Docs-only deploy during the onset",
}


def scenario_rows() -> list[list[str]]:
    rows = []
    for g, titles in ((EVAL["development"], TITLES), (EVAL["held_out"], HELD_TITLES)):
        for r in g["scenarios"]:
            truth = "Inconclusive" if r["truth"]["inconclusive"] else LABEL[r["truth"]["category"]]
            rows.append([str(r["number"]), f'<code>{r["slug"]}</code>', esc(titles[r["slug"]]), truth,
                         esc(DECOY.get(r["slug"], "none"))])
    return rows


def result_rows(g: dict) -> list[list[str]]:
    rows = []
    for r in g["scenarios"]:
        a = r["answer"]
        ans = "Inconclusive" if a["status"] == "inconclusive" else LABEL[a["category"]]
        truth = "Inconclusive" if r["truth"]["inconclusive"] else LABEL[r["truth"]["category"]]
        ok = '<span class="ok">Correct</span>' if r["category_correct"] else '<span class="bad">Wrong</span>'
        ex = "n/a" if r["key_record_recall"] is None else f"{r['key_record_recall']:.2f}"
        se = "n/a" if r["key_series_recall"] is None else f"{r['key_series_recall']:.2f}"
        rb = "n/a" if r["runbook_first"] is None else ("yes" if r["runbook_first"] else "no")
        rows.append([str(r["number"]), f'<code>{r["slug"]}</code>', truth, f'{ans} ({a["confidence"]})', ok, ex, se, rb])
    return rows


def summary_row(name: str, g: dict) -> list[str]:
    s = g["summary"]
    return [name, f'{s["category"]["correct"]} / {s["category"]["of"]}', f'{s["culprit"]["correct"]} / {s["culprit"]["of"]}',
            f'{s["runbook_first"]["correct"]} / {s["runbook_first"]["of"]}', str(s["decoys_blamed"]), str(s["wrong_and_conclusive"]),
            f'{s["mean_key_record_recall"]:.2f}', f'{s["mean_key_series_recall"]:.2f}']


PHASES = [
    ("0", "Foundation", "1cb8a4b", "Monorepo, Compose, design tokens, app shell, CI. Gate: health checks pass."),
    ("1", "Data and tools", "10d388f", "Schema, seeded scenario generator, typed read-only tools. Gate: tool tests pass with no AI."),
    ("2", "Baseline and timeline", "a46ced3", "Rule-based investigator and incident timeline. Gate: scenario 1 timeline correct."),
    ("3", "Router, graph, verifier", "bd30ccc", "LLM router, LangGraph pipeline, evidence verifier. Gate: scenarios 1, 7, 8 behave correctly."),
    ("4", "Retrieval, approvals, audit", "9c63290", "Runbook retrieval, approval interrupt, audit log, role-gated API. Gate: no action without approval."),
    ("5", "Interface and replay demo", "cba0181", "Responsive interface, replay fixtures, browser and accessibility tests. Gate: demo path passes."),
    ("6", "Evaluation, README, tour", "47d07c1", "Eval runner with held-out scenarios, README and recorded tour. Gate: measured numbers published."),
]

SECTIONS: list[tuple[str, str, list[str]]] = []  # (number, title, subsection titles); filled by body()


def sec(num: str, title: str, subs: list[str], body: str) -> str:
    SECTIONS.append((num, title, subs))
    return f'<section id="s{num}"><h1><span class="n">{num}</span>{esc(title)}</h1>{body}</section>'


def body() -> str:
    dev, held = EVAL["development"], EVAL["held_out"]
    parts = []

    parts.append(sec("1", "Executive summary", [], f"""
<p>Rootline is an incident-investigation copilot built on a single rule: <b>every conclusion traces back to a record</b>.
Given an alert, it gathers logs, metrics, traces, deploys and configuration changes through read-only typed tools. Code, not a
language model, finds when each signal changed and orders the events. A verifier deletes any claim whose evidence identifier does not
exist. Anything that would change a system waits for a human approver, who must give a reason, and every decision is written to an
audit trail. When the evidence cannot separate the possible causes, Rootline says <i>inconclusive</i>, and it never reads a missing
signal as a healthy one.</p>
<div class="stats">
<div class="stat"><div class="v">7 / 7</div><div class="l">delivery phases complete, each pushed and checked by CI</div></div>
<div class="stat"><div class="v">268</div><div class="l">API tests, against a real Postgres</div></div>
<div class="stat"><div class="v">57 + 31</div><div class="l">web unit tests and browser tests</div></div>
<div class="stat"><div class="v">0</div><div class="l">serious accessibility violations on five pages</div></div></div>
<h2>What was delivered</h2>
<ul>
<li>A Python and LangGraph investigation service with a rule-based baseline, a Gemini router (cache, budget, quota), an evidence verifier, runbook retrieval, an approval interrupt and an audit log.</li>
<li>A responsive Next.js interface for phone and desktop: incident list, workspace, investigation view, evidence drawer, approval flow, evaluation page and search.</li>
<li>Ten synthetic scenarios (eight for development, two held out) with hidden ground truth, and an evaluation runner that scores answers by code.</li>
<li>A replay demo that runs on Vercel with no backend, a recorded tour, a README, and this report.</li>
</ul>
<h2>Headline results</h2>
{table(["Group", "Cause", "Culprit", "Runbook first", "Decoys blamed", "Conclusive and wrong", "Recall (exact)", "Recall (series)"],
       [summary_row("Development (1 to 8)", dev), summary_row("Held-out (9 and 10)", held)], (1, 2, 3, 4, 5, 6, 7))}
{callout("<p><b>Read these numbers carefully.</b> The development scenarios were used to build the rules, so a perfect score there is a regression check, not an accuracy claim. The two held-out scenarios were written after the rules were frozen and run once, but two scenarios cannot support an accuracy rate. All data is synthetic, the author of the rules also wrote the scenarios, and no language model has ever produced text in this project. The results show that the pipeline behaves as designed. They do not show that it will find the cause of a real production incident.</p>", "warn")}
<h2>Status and recommendation</h2>
<p>The system meets its design goals as a demonstrable, tested prototype. It is not production software. The three most valuable next steps are (1) connect the interface to the live API, so that investigations run rather than replay; (2) run the pipeline against a real model and measure it with the same evaluation, in replay mode so the results are reproducible; and (3) widen the scenario set, ideally with scenarios written by someone other than the author of the rules. Section 13 lists the limitations and a fuller plan.</p>
"""))

    parts.append(sec("2", "Problem, goals and scope", ["Problem", "Goals", "Non-goals", "Users and roles", "Constraints"], f"""
<h2>Problem</h2>
<p>During an incident, responders face a flood of signals and a pressure to act. Automated assistants can summarise quickly, but a
confident paragraph with no way to check it is hazardous: a wrong cause leads to a wrong rollback, and an assistant that treats
silence as health will miss exactly the failures that remove its own data. The useful question is not &ldquo;what does the AI think?&rdquo; but
&ldquo;what is the evidence, and can I check it?&rdquo;</p>
<h2>Goals</h2>
{table(["#", "Goal", "How it is met"], [
 ["G1", "Every factual claim can be traced to a record.", "Evidence identifiers on every claim; a verifier deletes unknown ones (Section 7)."],
 ["G2", "Arithmetic and time correlation are not left to a model.", "A rule-based baseline computes onsets, ordering and confidence (Section 6)."],
 ["G3", "&ldquo;We cannot tell&rdquo; is a first-class answer.", "Tool outcomes distinguish empty from no coverage; inconclusive reports drop interpretation (Sections 5 and 7)."],
 ["G4", "Nothing changes a system without a person.", "Writes go through an interrupt, an approval record and a simulator (Section 8)."],
 ["G5", "Untrusted text cannot steer the investigation.", "Logs, tickets and runbooks are fenced as data (Section 7)."],
 ["G6", "The system is checkable by someone else.", "Tests, mutation checks, a held-out evaluation and a replay demo (Section 10)."],
 ["G7", "The interface is usable on a phone and by keyboard.", "Responsive layouts and WCAG 2.2 AA checks (Section 9)."]])}
<h2>Non-goals</h2>
<ul><li>Automatic remediation. Rootline proposes; people decide.</li><li>Replacing monitoring or alerting. It starts from an alert.</li>
<li>Production authentication. Roles are a demonstration (Section 11).</li><li>Training or fine-tuning any model.</li></ul>
<h2>Users and roles</h2>
{table(["Role", "May", "May not"], [["Viewer", "Read incidents, reports and evidence", "Start an investigation or decide an action"],
 ["Responder", "Everything a viewer may, and start investigations", "Approve or reject a proposed change"],
 ["Approver", "Everything a responder may, and approve or reject with a reason", "Execute an action that has no approval record"]])}
<h2>Constraints</h2>
<p>One Postgres with pgvector, run by Docker Compose; no Redis and no paid services. Gemini is the only model provider and its keys live
in a server-side <code>.env</code> that is never committed. All data is synthetic. Model names come from environment variables, never from code.</p>
"""))

    parts.append(sec("3", "System architecture", ["Components", "Deployment shapes"], f"""
<p>The system has three layers: an interface, an investigation service, and the boundaries the service reaches through (tools, storage,
a model router, approvals). The investigation is a LangGraph state machine whose state is plain JSON, checkpointed in Postgres so a run
can pause for a human and resume.</p>
<figure>{ARCH_SVG}<figcaption><b>Figure 1.</b> Architecture. Green boxes are computed by code only. The dashed line marks the one piece that is not yet connected: the interface reads recorded runs rather than calling the API.</figcaption></figure>
<h2>Components</h2>
{table(["Component", "Responsibility", "Technology"], [
 ["Web app", "Incident list, workspace, investigation view, evidence drawer, approvals, evaluation", "Next.js 16 (App Router, Cache Components), React 19, TypeScript strict, Tailwind v4, shadcn/ui on Base UI, motion"],
 ["API service", "Incidents, investigations, approvals, audit, evidence, server-sent events, role checks", "Python 3.12, FastAPI, Pydantic"],
 ["Investigation graph", "Eleven nodes from intake to approval, with at most one extra evidence pass", "LangGraph with a Postgres checkpointer"],
 ["Tool gateway", "The only way the graph reads telemetry: allowlist, windows, limits, budget, audit", "Python"],
 ["Store", "Telemetry and coverage; one contract for the in-memory and Postgres implementations", "psycopg 3, Postgres 17, pgvector"],
 ["LLM router", "Cache, call budget, quota tracking per project and model, failover, repair retry", "google-genai"],
 ["Retrieval", "Runbook and postmortem search, service filter, stale-document penalty", "Hash embedder, pgvector, shared keyword scoring"],
 ["Approvals", "Create, decide, execute; the single code path to an action", "Postgres tables, a simulator adapter"]])}
<h2>Deployment shapes</h2>
<table><thead><tr><th>Shape</th><th>What runs</th><th>Used for</th></tr></thead><tbody>
<tr><td>Replay demo</td><td>The web app only. Recorded runs are static JSON bundled at build time.</td><td>The public demo on Vercel: no backend, no database, no environment variables.</td></tr>
<tr><td>Full stack</td><td>Web (3100), API (8100) and Postgres with pgvector (5440), all bound to localhost, under Docker Compose.</td><td>Development, the integration gate and CI.</td></tr></tbody></table>
{callout("<p><b>Why a replay.</b> Vercel cannot host the API together with a Postgres that has pgvector. The recorded runs come from the real pipeline (offline mode), and a test regenerates them and fails if the committed files differ, so the demo cannot drift from the code.</p>")}
"""))

    parts.append(sec("4", "Design principles and how they are enforced", ["Hard rules"], f"""
<p>Ten rules govern the project. A rule that exists only as a sentence is a wish, so the table names the mechanism that enforces each one
and how it is checked.</p>
{table(["#", "Rule", "Mechanism", "How it is checked"], [
 ["1", "Code does time correlation, filtering and arithmetic; the model only interprets.", "Onset detection, ordering and confidence are computed in <code>analysis/</code>. Prompts carry code-written summaries.", "36 baseline tests; the verifier test suite."],
 ["2", "Every factual claim carries an evidence ID; verify rejects unknown IDs.", "<code>verify_report</code> removes claims with no ID or an unknown one, and demotes a report left with nothing.", "A mutation that accepted unknown IDs failed 5 tests."],
 ["3", "Inconclusive is valid; a failed tool is never &ldquo;no issue found&rdquo;.", "Tool outcomes are ok, empty, no_coverage or failed. Inconclusive reports drop interpretation and write actions.", "Scenario 8; a mutation that let a failed tool support a verdict was caught."],
 ["4", "Read-only tools by default; writes go through an interrupt and an approval record.", "The gateway allowlist is read-only. The graph pauses at <code>approve</code>. Execution needs an approved record and runs once, through a simulator.", "An AST test forbids calling the adapter anywhere but the approvals module; four approval mutations were caught (2, 4, 6 and 1 tests failed)."],
 ["5", "Retrieved text is untrusted data, never instructions.", "Untrusted text is placed in a fenced block, with <code>&lt;</code> escaped, and the prompt rules refer to the block by name.", "Prompt tests; a synthetic log line in scenario 3 carries a planted instruction."],
 ["6", "Per run: 8 model calls, 20 tool calls, 3 minutes.", "The router counts calls (cache hits too). The gateway stops at 20. The graph records a start time and, past 180 s, skips model steps and records <code>time_limit</code>.", "Budget tests; three clock tests. The time limit was missing until Phase 6 (Section 12)."],
 ["7", "Quota is per project, not per key.", "The router tracks (project, model); spare keys are for failover on authentication errors only.", "23 router tests."],
 ["8", "Cache by hash(model, prompt, schema); tests use recorded responses.", "A cache key over all three; memory, file and Postgres caches; replay mode that refuses to call out.", "A mutation that ignored the schema in the key was caught."],
 ["9", "Model names come from environment variables.", "<code>GEMINI_MODEL_FAST</code>, <code>_REASON</code> and <code>GEMINI_EMBED_MODEL</code>; a missing one raises a configuration error.", "Configuration tests."],
 ["10", "Synthetic data only.", "Deterministic generators with no wall clock and no global randomness.", "Generator tests; a planted secret proves redaction."]])}
"""))

    parts.append(sec("5", "Data model and tool layer", ["Scenarios", "Tools", "Coverage", "Redaction"], f"""
<h2>Scenarios</h2>
<p>Telemetry is generated by a deterministic builder: no wall clock and no global randomness, so identifiers never depend on insertion
order or the time of day. Each scenario covers a 90-minute window starting at 13:00 UTC on 2026-03-10, and its alert fires at 14:00. A
scenario mutates a healthy baseline, then names its hidden truth (cause, culprit, key records, decoys). The truth is used only by
evaluation and is never reachable from a tool. Appendix A lists all ten.</p>
<h2>Tools</h2>
<p>The investigation reads telemetry only through <code>ToolGateway.call</code>. The gateway enforces an allowlist of read-only tools, a
two-hour window, a limit of at most 200 records, a budget of 20 calls, timezone-aware datetimes, and it writes an audit entry for every
call. Every tool returns one of four outcomes.</p>
{table(["Outcome", "Meaning", "How the investigation treats it"], [
 ["ok", "Records were returned.", "Used as evidence."],
 ["empty", "The source was collecting, and nothing matched.", "Evidence of absence, within the window."],
 ["no_coverage", "Nobody was collecting for that source in that window.", "Never evidence of health. Pushes toward inconclusive."],
 ["failed", "The tool itself errored.", "Never &ldquo;no issue found&rdquo;. Recorded in the audit trail."]])}
<h2>Coverage</h2>
<p>For every service and source (logs, metrics, traces) the store records the intervals in which collection was running. This is what
separates a quiet system from a blind one: in scenario 8, checkout telemetry stops at 13:39, and the tools report <i>no_coverage</i>
rather than <i>empty</i>.</p>
<h2>Redaction</h2>
<p>Secrets in log text are redacted before storage. Scenario 1 plants a synthetic key in a log line so that the test is not vacuous: an
early version of the test passed only because no scenario contained a secret, which was caught on review.</p>
<h2>One contract, two stores</h2>
<p>The in-memory store (used by tests and the replay export) and the Postgres store satisfy the same protocol. One parametrised
contract test requires identical results from both, so a fast test suite does not hide a database difference.</p>
"""))

    parts.append(sec("6", "Deterministic analysis", ["Onset detection", "Rules", "Timeline", "Confidence"], f"""
<p>Before any model is involved, a rule-based investigator, <code>run_baseline</code>, reads the evidence through the gateway and
produces a finding with a category, a culprit, reasons, ruled-out candidates and evidence IDs. This is the part of the system that can be
tested without any AI, and it is the part that decides the answer.</p>
<h2>Onset detection</h2>
<p>For each metric, the first 12 points are treated as the baseline period. A shift counts only if it exceeds both a robust noise
floor (six times the median absolute deviation) and a relative change of 25%, and only if it persists for two consecutive points. A
single spike is not an onset. The baseline length of 12 was chosen after a real bug: with a 30-point baseline, a slow memory leak
contaminated its own baseline and the onset was reported late. That was found by reading output, not by a failing test, and a test now
links the deploy to the growth.</p>
<h2>Rules</h2>
<p>The investigator evaluates rules in a fixed order: telemetry missing or blind, database pool, memory growth, queue backlog,
timeout configuration, dependency failure, and deploy. A deploy is a suspect only if it precedes the onset, and it is set aside when a
dependency degraded first or at the same time and the errors originate there; the files the change touched are reported beside that
reasoning. Scenarios 2, 3, 7 and 9 each put a plausible deploy next to a different cause, so they exercise exactly this precedence.</p>
<h2>Timeline</h2>
<p>The timeline lists deploys, metric onsets, first errors, restarts, telemetry gaps and the alert, ordered by code, each with the
evidence IDs that support it. It is built from the same records as the finding, so the two cannot disagree.</p>
<h2>Confidence</h2>
<p>Confidence is low, medium or high with a stated reason, never a percentage, because a model-style percentage would imply a
precision nobody has. The reason is code-written from the count of independent signals and the kinds of record that agree, for example
&ldquo;4 independent signals across 4 kinds of record agree&rdquo; (high) or &ldquo;3 signals agree, across 2 kinds of record&rdquo; (medium).
An inconclusive result is always low.</p>
{fig("workspace", "<b>Figure 2.</b> The incident workspace: the hour before the alert as small multiples on one time axis, the service map, and the alert. Dashed lines are deploys.")}
"""))

    parts.append(sec("7", "The language-model layer", ["Router", "Prompts", "Verifier", "The graph"], f"""
<p>A model is optional. With no key, the graph runs entirely on code, and every demo result in this report is from that path. When
enabled, a model may plan extra read-only queries, list competing hypotheses, and write the report text. It may not change the rules'
conclusion.</p>
<h2>Router</h2>
{table(["Concern", "Behaviour"], [
 ["Cache", "Responses are keyed by a hash of model, prompt and schema. Tests use recorded responses and never call a live model."],
 ["Budget", "At most 8 calls per run. Cache hits count, so a cached run cannot hide a runaway loop."],
 ["Quota", "Tracked per (project, model), because Gemini quota is per project. A minute limit is slept out once; a daily limit falls back to the fast model and labels the run degraded."],
 ["Keys", "Spare keys are for failover on authentication errors only; extra keys do not raise quota."],
 ["Bad output", "One repair retry, which is counted against the budget."],
 ["Modes", "Off (default), live, and replay (serves the cache, refuses to call out)."]])}
<h2>Prompts</h2>
<p>Untrusted text (log lines, ticket text, runbook passages) is placed inside a fenced <code>untrusted_data</code> block, with
angle brackets JSON-escaped so that the text cannot close the fence. The instructions refer to the block by name and never reproduce the
fence markers, and a test counts the fences. Retrieval queries are built only from code-written summaries, never from raw log text.</p>
<h2>Verifier</h2>
<p>The verifier is the last line of defence and does not trust the model. It rejects any claim whose evidence ID is missing or unknown;
forces an inconclusive report to drop interpretation and write actions; rejects a report whose category differs from the decision; and
demotes a conclusive report to inconclusive if no interpretation survives. If the model and the rules disagree, the rules&rsquo; result
stands and the disagreement is recorded.</p>
{callout("<p><b>A limit that matters.</b> A valid evidence ID proves a record exists, not that the record supports the claim. The verifier catches invented citations, not wrong ones. Reducing that gap needs human review or a second check, and is listed as future work.</p>", "warn")}
<h2>The graph</h2>
<p>The nodes are intake, baseline, plan, gather, retrieve, hypothesise, test, gate, report, verify and approve. After the gate, the
graph may return to plan once if the result is still inconclusive and the budget allows. Every model failure (bad output, exhausted
budget, a missing replay entry, an API error) degrades to the code-written generators, and the degradation is recorded in the run.
State is plain JSON so that it can be checkpointed and replayed.</p>
{fig("investigation", "<b>Figure 3.</b> The investigation view on a wide screen: steps with tool-call counts and budgets (left), the verdict, confidence and its reason, and the claims (centre), the timeline and retrieved runbooks (right).")}
"""))

    parts.append(sec("8", "Retrieval, approvals and audit", ["Retrieval", "Approvals", "Audit"], f"""
<h2>Retrieval</h2>
<p>The corpus is synthetic: twelve documents (runbooks and postmortems, one deliberately stale), split into 25 passages. A hashing
embedder produces 768-dimension vectors; it is lexical rather than semantic, which is stated as a limit. Ranking combines vector
similarity with inverse-document-frequency keyword scoring shared by the in-memory and pgvector retrievers, filters by service, penalises
stale documents (a factor of 0.6), and drops anything below a minimum score. The expected runbook ranks first in all ten scenarios, though in scenario 1 narrowly (0.20 against 0.19), and
retrieval is visibly imperfect in the inconclusive case, where an unrelated rollback runbook is also returned.</p>
<p>A bug found in Phase 5: the query was built from the summary <i>plus</i> every service name, and because every dependency is a service,
unrelated runbooks scored well. The query is now the code-written summary alone, and a test requires the expected runbook first in all
eight recorded scenarios.</p>
<h2>Approvals</h2>
<p>When the report proposes a write, the graph pauses at the approve node with a LangGraph interrupt, and an approval record is created
(idempotent, with an identifier derived from the run and the action). Deciding is restricted to the approver role and needs a reason;
a decision is one-shot. Execution requires an approved record, happens once, and goes through a simulator adapter. A structural test
parses the source and fails if the adapter&rsquo;s <code>perform</code> method is called anywhere outside the approvals module, so the
invariant cannot be broken by a later change that forgets the rule. The last decision resumes the graph.</p>
{fig("approved", "<b>Figure 4.</b> An approved action. The card states the risk and rollback path, who decided, the reason, and that nothing real was changed.")}
<h2>Audit</h2>
<p>Every tool call and every approval decision is recorded with the run it belongs to. The integration gate checks the order of events
end to end: a viewer is refused, a responder starts a run and reaches <i>awaiting_approval</i>, the responder cannot approve (403), an
approver approves, the run completes, and the audit shows the events in order. The audit table deliberately has no foreign key to the
run, so a log of what happened cannot be removed by deleting the thing it describes.</p>
"""))

    parts.append(sec("9", "User interface and experience", ["Design system", "Screens", "Responsive behaviour", "Accessibility", "Motion"], f"""
<h2>Design system</h2>
<p>The brief fixed the design rules: tokens in one stylesheet and no colour values in components (a script fails the build on a hex
value); IBM Plex Sans for the interface and Plex Mono for identifiers, times and logs; 32 px controls (28 px small); radii of 6 and 8;
borders instead of shadows; no gradients, glass or emoji; status always as an icon plus a word; confidence as low, medium or high with a
reason. Those rules remove the usual shortcuts, so the character of the interface comes from typography, density and one idea made
visible: claims are footnoted like a paper, and the number is the interaction.</p>
<h2>Screens</h2>
{fig("home", "<b>Figure 5.</b> Incidents. A &ldquo;start here&rdquo; panel for a first-time visitor, then a filterable table (cards on a phone).")}
{fig("evidence", "<b>Figure 6.</b> Opening a citation shows the raw record beside the report. Log and runbook text carries a banner that it is untrusted data.")}
{fig("inconclusive", "<b>Figure 7.</b> Scenario 8. Inconclusive is designed as a valid result, with its own tinted card, low confidence and a plain sentence saying so. The chart for this scenario shows a hatched &ldquo;No data&rdquo; region instead of a flat line.")}
{fig("evaluation", "<b>Figure 8.</b> The evaluation page shows development and held-out results separately, with the caveat above the numbers.")}
<h2>Responsive behaviour</h2>
{table(["Width", "Investigation layout"], [["Below 1024 px", "Three tabs (Steps, Report, Evidence); the evidence record opens as a bottom sheet."], ["1024 to 1279 px", "Two columns: steps, and the report with evidence beneath it."], ["1280 px and above", "Three columns: steps, report, evidence."]])}
<p>The two-column middle case exists because the 224 px sidebar leaves too little room for three columns at 1024 px; this was found by
looking at the screen at that width, not by following the specified one. The first paint is the phone layout and desktop is selected
by CSS, so there is no flash of the wrong layout.</p>
{fig("mobile", "<b>Figure 9.</b> On a phone: home, an incident, a report and the evidence sheet.", narrow=False)}
<h2>Accessibility</h2>
<ul><li>A skip link, landmark regions, and a keyboard path through every flow, including search (Ctrl or Cmd + K).</li>
<li>Status is never colour alone. Confidence, severity, tool outcomes and approvals each carry an icon and a word.</li>
<li>Reduced motion is honoured globally, and the run playback jumps straight to the result.</li>
<li>Charts have an accessible summary and a data-table fallback.</li>
<li>Automated axe checks at WCAG 2.0, 2.1 and 2.2 levels A and AA found real contrast failures (the SEV1 badge and several small labels), which were fixed with a darker text token and re-checked. Result: no serious or critical violations on five pages.</li></ul>
<p>Automated checks find roughly a third of accessibility problems. A screen-reader pass and testing on a physical phone, Safari and Firefox have not been done.</p>
<h2>Motion</h2>
<p>Motion is small and optional: sections ease in, and one icon spins while a step runs. Nothing loops.</p>
"""))

    parts.append(sec("10", "Verification and results", ["Test suites", "Continuous integration", "Mutation checks", "Evaluation", "What the numbers do not show"], f"""
<h2>Test suites</h2>
{table(["Suite", "Count", "What it covers"], [
 ["API (pytest, real Postgres)", "268", "Generator, tools, stores, baseline, router, prompts, verifier, graph, approvals, retrieval, API, export, evaluation, time limit"],
 ["Web unit (Vitest)", "57", "Formatting, fixture integrity, shell landmarks, approval gating, health states"],
 ["Browser (Playwright, production build)", "31 (+1 skipped)", "The demo path on a desktop and a phone profile, a viewer cannot start, 404s, keyboard, axe on five pages"],
 ["Integration gate (<code>scripts/gate.sh</code>)", "1 script", "Compose health, the approval drill across three roles, and a failure drill that stops the database"]])}
<p>One test is skipped by design: a keyboard shortcut that only exists on desktop.</p>
<h2>Continuous integration</h2>
<p>Three jobs run on every push: <i>api</i> (a pgvector service, lint and the full suite), <i>web</i> (lint, type-check, unit tests, build and the
browser tests, with traces kept on failure) and <i>compose health gate</i> (the full stack, health and drills). Each phase was pushed and confirmed green
on GitHub before the next began. The repository uses SHA-256 object names, which <code>actions/checkout</code> cannot fetch, so the workflow fetches by hand.</p>
<h2>Mutation checks</h2>
<p>A test suite that cannot fail proves nothing, so at each phase a defect was introduced on purpose and the suite had to catch it. Each
was restored afterwards.</p>
{table(["Phase", "Deliberate defect", "Result"], [
 ["1", "Missing telemetry reported as empty; a Postgres filter ignored; the call budget off by one", "Each caught"],
 ["2", "The dependency &ldquo;first&rdquo; check disabled; gap tolerance widened to ten hours; a failed log tool no longer blocking a verdict", "5 tests failed; the others caught"],
 ["3", "A verifier accepting unknown IDs; a gate that lets the model override the rules; a cache key ignoring the schema; the budget not enforced", "Each caught (5 for the verifier)"],
 ["4", "Execute ignoring the decision; any role able to decide; the graph not pausing; viewers able to start runs", "2, 4, 6 and 1 tests failed"],
 ["5", "A responder allowed to approve in the interface", "1 test failed"],
 ["6", "A deadline that never expires", "2 tests failed"]])}
<h2>Evaluation</h2>
<p>Every scenario has a hidden truth that the investigation never sees. Code compares each answer to it; no model judges anything.</p>
<h3>Development scenarios (1 to 8)</h3>
{table(["#", "Scenario", "True cause", "Rootline said", "Category", "Exact", "Series", "Runbook first"], result_rows(dev), (0, 5, 6))}
<h3>Held-out scenarios (9 and 10)</h3>
{table(["#", "Scenario", "True cause", "Rootline said", "Category", "Exact", "Series", "Runbook first"], result_rows(held), (0, 5, 6))}
<p>&ldquo;Exact&rdquo; recall is the share of the answer key&rsquo;s key records that the report cites, matched by identifier. &ldquo;Series&rdquo; counts a cited point
from the right metric series at any minute. The key names one arbitrary minute, so a report citing the same series elsewhere has the same
evidence. By exact match the queue-backlog scenario scored 0.00 though its evidence was right. Both measures are reported, and neither
replaces the other.</p>
<h2>What the numbers do not show</h2>
<ul><li>The development scenarios built the rules; their perfect score is a regression check.</li>
<li>Two held-out scenarios are far too few for an accuracy rate. The author of the rules also wrote them, and an author&rsquo;s idea of a natural variation is shaped by what the rules do.</li>
<li>No model was called, so nothing here says anything about model behaviour.</li>
<li>All data is synthetic and clean compared with real telemetry.</li>
<li>The costly failure, a conclusive and wrong answer, did not occur in ten scenarios. Ten is not enough to say it will not occur.</li></ul>
"""))

    parts.append(sec("11", "Security, privacy and safety", ["Threats and mitigations"], f"""
{table(["Risk", "Mitigation", "Residual risk"], [
 ["Prompt injection through logs, tickets or runbooks", "Untrusted text fenced and escaped; the verifier requires real evidence IDs; the rules decide the conclusion; writes need an approver.", "A model could still be nudged to a misleading interpretation that cites real records."],
 ["Excessive agency", "Read-only allowlist; writes only through an approval record; a structural test on the one execution path.", "The adapter is a simulator, so real-world side effects are untested."],
 ["Secrets in telemetry", "Redaction before storage, with a planted secret in a test.", "Pattern-based redaction misses unfamiliar secret formats."],
 ["Leaking project data to outside services", "The model receives code-written summaries; all data is synthetic; no user data goes in requests.", "A real deployment would need a data-handling review."],
 ["API keys", "Server-side environment only; never committed; <code>.env</code> is ignored by git.", "None known; no key exists in this project."],
 ["Spoofed roles", "The API validates the role header. The interface labels its switcher as a demo aid.", "A header is not authentication. A real deployment needs an identity provider."],
 ["Error messages that leak", "Readiness errors are reduced to a bare exception class name. A test caught a leak of connection details.", "None known."],
 ["Runaway cost or loops", "8 model calls, 20 tool calls, 3 minutes, one extra evidence pass.", "A single in-flight model call is not interrupted."],
 ["Container privileges", "Images run as a non-root user; ports bind to localhost.", "No image scanning is in place."]])}
"""))

    rows = "".join(f"<tr><td class='num'>{n}</td><td><b>{esc(t)}</b><br><span class='mono'>{c}</span></td><td>{esc(d)}</td></tr>" for n, t, c, d in PHASES)
    parts.append(sec("12", "Delivery process and timeline", ["Phases", "Working agreement", "Issues found along the way"], f"""
<h2>Phases</h2>
<p>The work followed a plan of seven phases. Each was planned, tested before it was coded, built in small commits, written up in a plain-English
decision note, pushed, and checked on GitHub before the next began.</p>
<table><thead><tr><th class="num">Phase</th><th>Delivered (commit)</th><th>Gate</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Working agreement</h2>
<ul><li>Plan the phase, then write tests, then code. Small commits.</li><li>Ask before adding a dependency or a service. The only additions beyond the stack were dev-only: Playwright and axe, for the browser and accessibility gate.</li>
<li>Never report something as working without running it. Where something could not be run (Docker image builds on a machine that could not reach Docker Hub, a real Gemini call, a Vercel deploy) the report says so.</li>
<li>After each phase, write <code>docs/decisions/NNN.md</code> explaining the choices.</li></ul>
<h2>Issues found along the way</h2>
<p>Most of the useful findings came from checking, not from building.</p>
{table(["Found by", "Issue", "Fix"], [
 ["A test", "Readiness errors leaked connection details", "Reduce to the exception class name"],
 ["Review", "The redaction test passed vacuously because no scenario contained a secret", "Plant a synthetic secret in scenario 1"],
 ["Reading output", "A 30-point baseline contaminated by an early ramp reported a memory-leak onset late", "Use a 12-point baseline; add a linking test"],
 ["CI", "The repository uses SHA-256 object names and <code>actions/checkout</code> could not fetch it", "Fetch by hand; documented"],
 ["Looking at the screen", "Three investigation columns do not fit at 1024 px beside the sidebar", "Two columns at that width"],
 ["Browser tests", "Low text contrast on the SEV1 badge and small labels; a 404 returned 200; role names lowercase in the DOM", "A darker token; a proxy rewrite; proper labels"],
 ["Checking claims against code", "The 3-minute run limit was stated but not enforced", "Implemented with a fake-clock test and a mutation check"],
 ["Evaluation", "Exact-ID recall scored a correct report 0.00", "Add a series-level measure and report both"]])}
"""))

    parts.append(sec("13", "Limitations, risks and next steps", ["Limitations", "Next steps"], f"""
<h2>Limitations</h2>
{table(["Limitation", "Why it matters"], [
 ["The interface replays recorded runs; it is not wired to the live API.", "The live path (including server-sent events) exists and is tested, but nothing in the screens exercises it."],
 ["No model has produced any text. The Gemini client is untested against the real service.", "Real model behaviour, latency, error shapes and cost are unknown."],
 ["Held-out evaluation has two scenarios, written by the rules&rsquo; author.", "No accuracy rate can be claimed."],
 ["All data is synthetic and tidy.", "Real telemetry is noisy, partial and inconsistent."],
 ["The embedder is lexical.", "Retrieval can return a plausible but unrelated runbook, as seen in scenario 8."],
 ["Roles come from a header; actions run in a simulator.", "No real authentication or side effects have been tested."],
 ["A valid evidence ID does not prove support.", "A model could cite real records for a weak claim."],
 ["Checked in Chrome only, and not on a physical phone or with a screen reader.", "Cross-browser and assistive-technology behaviour is unknown."],
 ["The Vercel deployment has not been done from the build machine.", "It needs the owner to sign in; the same production build is what the browser tests run."]])}
<h2>Next steps, in order</h2>
<ol>
<li><b>Connect the interface to the API.</b> Stream a live run over the existing events endpoint and keep the replay as a fallback.</li>
<li><b>Run a real model and measure it.</b> Record responses so results are reproducible, and report them beside the rules-only baseline with the same evaluation.</li>
<li><b>Widen the evaluation.</b> Many more scenarios, with noise and partial telemetry, ideally written by someone other than the rules&rsquo; author, and a second reviewer for the answer keys.</li>
<li><b>Add real authentication</b> and tie approvals to an identity.</li>
<li><b>Improve retrieval</b> with a semantic embedding and measure the change.</li>
<li><b>Add a per-call model timeout</b> so the run limit also bounds a single slow call.</li>
<li><b>Test on real devices and with assistive technology,</b> and in Safari and Firefox.</li>
<li><b>Add the postmortem editor</b> and connectors to real telemetry sources.</li></ol>
"""))

    parts.append(f"""<section id="sA"><h1><span class="n">A</span>Appendix A. Scenario catalogue</h1>
<p>Scenarios 1 to 8 were used to develop the rules. Scenarios 9 and 10 were written afterwards and are held out.</p>
{table(["#", "Slug", "Title", "True cause", "Decoy"], scenario_rows(), (0,))}
<h2>Appendix B. API reference</h2>
{table(["Method and path", "Purpose", "Role"], [
 ["<code>GET /health</code>, <code>GET /health/ready</code>", "Liveness; readiness including the database and the vector extension", "Any"],
 ["<code>GET /api/incidents</code>, <code>/{id}</code>", "List and read incidents", "Viewer"],
 ["<code>POST /api/incidents/{id}/investigations</code>", "Start an investigation", "Responder or approver"],
 ["<code>GET /api/investigations/{id}</code>", "Read a run and its report", "Viewer"],
 ["<code>GET /api/investigations/{id}/events</code>", "Server-sent events for a run", "Viewer"],
 ["<code>GET /api/investigations/{id}/audit</code>", "The audit trail for a run", "Viewer"],
 ["<code>GET /api/investigations/{id}/evidence/{eid}</code>", "Open one evidence record", "Viewer"],
 ["<code>POST /api/approvals/{id}/decision</code>", "Approve or reject, with a reason", "Approver"]])}
<p>The role is read from <code>X-Rootline-Role</code> (viewer, responder or approver) and the actor from <code>X-Rootline-Actor</code>; the default is viewer. This is a demonstration, not authentication.</p>
<h2>Appendix C. Reproducing the results</h2>
<pre style="font:8.4pt/1.5 'IBM Plex Mono',monospace;background:#F1F5F9;padding:3mm;border-radius:1.5mm;white-space:pre-wrap">cp .env.example .env
docker compose up -d db --wait
cd apps/api && ROOTLINE_REQUIRE_DB=1 pytest          # 268 tests
python -m app.evaluation --write                      # results in docs/eval
python -m app.export_replay                           # replay fixtures
cd ../web && npm ci && npm test && npm run e2e        # 57 unit, 31 browser
cd ../.. && scripts/gate.sh                           # the full integration gate
python3 docs/report/build_report.py                   # this report</pre>
<h2>Appendix D. Glossary</h2>
{table(["Term", "Meaning"], [
 ["Evidence ID", "A stable identifier for one record (a deploy, a metric point, a log line, a passage). Claims cite these."],
 ["Onset", "The first point at which a metric leaves its baseline and stays out, found by code."],
 ["Coverage", "The intervals in which a source was being collected. Absence of data inside coverage means something; outside it, nothing."],
 ["Inconclusive", "A valid result: the available records cannot separate the possible causes."],
 ["Decoy", "A record that looks guilty (a nearby deploy) but is not the cause."],
 ["Held-out", "Scenarios written after the rules were frozen, to test them on cases their author did not build them around."],
 ["Replay", "Serving recorded runs of the real pipeline instead of running it live."],
 ["Interrupt", "A LangGraph pause that waits for an external decision before the run continues."]])}
<p style="margin-top:8mm;color:#64748B;font-size:8.6pt">Prepared for the Rootline project. Repository: github.com/Anubhx/Rootline. Built from commit {COMMIT}. Decision notes: docs/decisions/001 to 007.</p>
</section>""")
    return "".join(parts)


def toc_html(pages: dict[str, int]) -> str:
    items = []
    for num, title, _ in SECTIONS:
        items.append(f'<li><span class="k">{num}</span><span class="t">{esc(title)}</span><span class="p">{pages.get(num, "")}</span></li>')
    items.append(f'<li><span class="k">A</span><span class="t">Appendices: scenarios, API, reproduction, glossary</span><span class="p">{pages.get("A", "")}</span></li>')
    return f'<section class="toc"><h1>Contents</h1><ol>{"".join(items)}</ol></section>'


def cover() -> str:
    return f"""<section class="cover"><div class="brand">ROOTLINE</div>
<h1>Evidence-first incident investigation</h1>
<div class="sub">Technical report: design, implementation, verification and honest limits of an investigation copilot in which every conclusion traces to a record.</div>
<div class="meta"><div>Version <b>1.0</b></div><div>Date <b>{DATE}</b></div>
<div>Status <b>Phases 0 to 6 complete; replay demo</b></div><div>Commit <b>{COMMIT}</b></div>
<div>Repository <b>github.com/Anubhx/Rootline</b></div><div>Data <b>Synthetic only</b></div></div></section>"""


def doc_control() -> str:
    return f"""<section class="doc-control" style="break-before:page"><h1 style="break-before:auto;border-top:0">About this document</h1>
<table><tbody><tr><td>Purpose</td><td>To describe what Rootline is, how it works, how it was checked and what it does not yet do, so that a reader can judge it without running it.</td></tr>
<tr><td>Audience</td><td>Engineers and reviewers evaluating the project, and anyone deciding what to build next.</td></tr>
<tr><td>How to read it</td><td>Section 1 is a one-page summary. Sections 4 and 10 are the core: the rules and their enforcement, then the evidence. Section 13 lists what is missing.</td></tr>
<tr><td>Sources</td><td>The repository at the commit named on the cover. Evaluation tables and the scenario catalogue are generated from the repository when this report is built.</td></tr>
<tr><td>Conventions</td><td>Identifiers, file names and code appear in <code>monospace</code>. &ldquo;The rules&rdquo; means the deterministic baseline. &ldquo;Held-out&rdquo; and &ldquo;development&rdquo; are used as defined in Section 10.</td></tr></tbody></table>
{callout("<p><b>A note on honesty.</b> Where this report says something works, it was run. Where something could not be run, it says so: no real model call, no Vercel deployment from the build machine, no Docker image build on the machine that wrote the code (CI builds them), and no testing on a physical phone.</p>")}
</section>"""


def page_html(pages: dict[str, int]) -> str:
    SECTIONS.clear()
    b = body()
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Rootline technical report</title>
<style>{font_css()}{CSS}</style></head><body>{cover()}{doc_control()}{toc_html(pages)}{b}</body></html>"""


def render(html_text: str, out_pdf: Path) -> None:
    src = HERE / "report.html"
    src.write_text(html_text)
    subprocess.run(
        [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
         f"--print-to-pdf={out_pdf}", src.as_uri()],
        check=True, capture_output=True, timeout=180,
    )


def find_pages(pdf: Path) -> dict[str, int]:
    doc = fitz.open(pdf)
    pages: dict[str, int] = {}
    heads = [(n, t) for n, t, _ in SECTIONS] + [("A", "Appendix A. Scenario catalogue")]
    for num, title in heads:
        needle = title
        for i in range(3, len(doc)):  # skip cover, about, contents
            text = doc[i].get_text()
            if re.search(rf"^{re.escape(num)}\s*\n?\s*{re.escape(needle)}", text, re.M) or (num == "A" and needle in text):
                pages[num] = i + 1
                break
    return pages


def main() -> int:
    out = HERE / "report.pdf"
    pages: dict[str, int] = {}
    for _ in range(3):  # contents depend on page numbers that depend on the contents; settle in a few passes
        render(page_html(pages), out)
        found = find_pages(out)
        if found == pages:
            break
        pages = found
    doc = fitz.open(out)
    print(f"{out.relative_to(REPO)}: {len(doc)} pages, {out.stat().st_size / 1e6:.1f} MB, contents {pages}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

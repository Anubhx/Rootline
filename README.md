# Rootline

**An incident investigation copilot that shows its working.** Every conclusion traces back to a record, and when the evidence is not enough it says so.

[![ci](https://github.com/Anubhx/Rootline/actions/workflows/ci.yml/badge.svg)](https://github.com/Anubhx/Rootline/actions/workflows/ci.yml)

## Launch video

[![Rootline launch video. Opens the portfolio page with the player.](docs/brag.jpg)](https://anubhx.runs-on.dev/#/works/rootline)

Watch it on [my portfolio](https://anubhx.runs-on.dev/#/works/rootline) or download [docs/brag.mp4](docs/brag.mp4). About 20 seconds, with sound.

## Demo

<p align="center">
  <em>Recorded with deterministic synthetic incident data — every tile shows code-first onset math, citation verification, role-gated approvals, and evaluation checks.</em>
</p>

<table width="100%">
  <tr>
    <td width="54%" align="center" valign="top">
      <img src="docs/assets/bento/incident-queue.gif" alt="Rootline incident queue with status badges" width="100%" />
      <br />
      <sub><strong>01 · Incident Queue</strong> — Conclusive, cleared &amp; inconclusive triage</sub>
    </td>
    <td width="46%" align="center" valign="top">
      <img src="docs/assets/bento/timeline-chart.gif" alt="Deterministic baseline latency and deploy onset chart" width="100%" />
      <br />
      <sub><strong>02 · Baseline &amp; Onset</strong> — Code-computed spike correlated to deploy</sub>
    </td>
  </tr>
</table>

<table width="100%">
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/bento/citation-verify.gif" alt="Citation verifier removing unknown evidence IDs" width="100%" />
      <br />
      <sub><strong>03 · Citation Verifier</strong> — Deletes unverified IDs &amp; links evidence drawer</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/bento/investigation-steps.gif" alt="LangGraph investigation pipeline steps and budget" width="100%" />
      <br />
      <sub><strong>04 · Investigation Graph</strong> — Budgeted steps from intake to verified report</sub>
    </td>
  </tr>
</table>

<table width="100%">
  <tr>
    <td width="52%" align="center" valign="top">
      <img src="docs/assets/bento/approval-gate.gif" alt="Role-gated rollback approval and audit trail" width="100%" />
      <br />
      <sub><strong>05 · Role-Gated Approval</strong> — Viewer refused, approver logged to audit</sub>
    </td>
    <td width="48%" align="center" valign="top">
      <img src="docs/assets/bento/eval-scorecard.gif" alt="Deterministic evaluation scorecard across 10 incidents" width="100%" />
      <br />
      <sub><strong>06 · Evaluation Matrix</strong> — 8/8 dev · 2/2 held-out · 0 decoys blamed</sub>
    </td>
  </tr>
</table>

**Live demo:** [rootline-byanubhav.vercel.app](https://rootline-byanubhav.vercel.app). It replays recorded runs on synthetic data, so no sign-in is needed. Try the bad deploy, the misleading deploy and the missing-telemetry incidents.

**Technical report:** [`docs/report/report.pdf`](docs/report/report.pdf), 30 pages covering the design, how each rule is enforced, the evidence, and what is still missing.

<details>
  <summary>Full 37-second tour (GIF &amp; 4K MP4)</summary>
  <br />
  <p><a href="docs/assets/demo.gif">Full tour GIF</a> · <a href="docs/assets/demo-4k.mp4">Watch in 4K</a> — captured from the real app by <a href="apps/web/scripts/record-demo.mjs"><code>record-demo.mjs</code></a> and animated with <a href="scripts/demo/video">Remotion</a>.</p>
</details>

## The idea

When production breaks, the useful question is not "what does the AI think?" but "what is the evidence, and can I check it?" Rootline is built around that.

- **Code does the arithmetic.** Time correlation, filtering and thresholds are computed by code. A model may only interpret what code found.
- **Every claim cites a record.** A sentence with no evidence ID, or one that does not exist, is deleted before you see it.
- **Inconclusive is an answer.** Missing telemetry is reported as missing. A tool that could not look is never "no issue found".
- **Reads are free, writes need a person.** Anything that changes a system pauses for an approver, with a written reason, and lands on an audit trail.
- **Retrieved text is data.** Logs, tickets and runbooks are fenced as untrusted. Nothing in them can instruct the investigation.
- **A hard budget.** At most 8 model calls, 20 tool calls and 3 minutes per run. The clock is checked between steps: past it, model steps are skipped, the rules' answer stands, and the run says it ran out of time. A single model call already in flight is not interrupted.

All data is synthetic. No real system is touched.

## Try it

This repo ships a **replay demo**: the web app serves recorded runs of the real pipeline on eight synthetic incidents, so it runs anywhere with no backend.

```bash
cd apps/web
npm install
npm run dev        # http://localhost:3000
```

Then open **scenario 1** (a bad deploy), **scenario 7** (a deploy that only looks guilty) and **scenario 8** (telemetry is missing, so the right answer is *inconclusive*). Use the role switcher in the top bar to see approvals gated by role, and press Ctrl or Cmd + K to search.

### Deploy the demo to Vercel

The replay demo needs no environment variables and no database.

```bash
cd apps/web
npx vercel            # preview
npx vercel --prod     # production
```

Set the project's root directory to `apps/web` if you deploy from the dashboard. Only the web app is deployed: it serves recorded runs, so the API and database are not needed. A multi-service setup (web plus the FastAPI service, joined by a Vercel service binding to `API_URL`) was tried locally with `vercel dev` and worked, but was left out on purpose: the API has header-based roles rather than real authentication, and there is no hosted database for it. This repository uses SHA-256 Git object names, which some Git integrations cannot clone yet; deploying with the CLI uploads the files directly and avoids that.

### Run the whole stack

The API, Postgres with pgvector and the web app, under Docker Compose:

```bash
cp .env.example .env
docker compose up --build    # web :3100, API :8100, Postgres :5440
```

`.env` is never committed. There is no model key in this project; without one the pipeline runs rules-only, which is what the demo shows.

## Screens, on a phone and on a desktop

![Home, an incident, a report and the evidence sheet on a phone](docs/assets/mobile.png)

Below 1024px the investigation is three tabs (Steps, Report, Evidence) and the evidence record opens as a bottom sheet. Between 1024 and 1279px it is two columns, and from 1280px it is three.

## What it does, step by step

```mermaid
flowchart LR
  A[Alert] --> B[Intake]
  B --> C["Baseline<br/>code finds onsets,<br/>deploys, dependencies"]
  C --> D[Plan]
  D --> E[Gather]
  E --> F["Retrieve<br/>runbooks, postmortems"]
  F --> G[Hypothesise]
  G --> H["Test<br/>every cited ID is checked"]
  H --> I{Gate}
  I -->|look again, once| D
  I --> J[Report]
  J --> K["Verify<br/>unknown IDs deleted"]
  K --> L{{"Approve<br/>human decides"}}
```

| Layer | Choice |
| --- | --- |
| Web | Next.js (App Router, Cache Components), TypeScript strict, Tailwind v4, shadcn/ui on Base UI, `motion` |
| API | Python 3.12, FastAPI, Pydantic, LangGraph with a Postgres checkpointer |
| Data | One Postgres with pgvector, run by Docker Compose |
| Model | Gemini only, behind a router that caches, budgets and tracks quota per project |

## What was measured

Ten synthetic incidents, each with a known cause the investigation never sees. Code compares its answer to that truth; no model judges anything, and no model was called.

| | Cause correct | Culprit correct | Right runbook first | Decoys blamed | Conclusive and wrong |
| --- | --- | --- | --- | --- | --- |
| Development (1 to 8) | 8 / 8 | 8 / 8 | 8 / 8 | 0 | 0 |
| **Held-out (9 and 10)** | 2 / 2 | 2 / 2 | 2 / 2 | 0 | 0 |

Read this carefully.

- Scenarios 1 to 8 were used to build the rules, so a perfect score there is a regression check, not an accuracy claim.
- Scenarios 9 and 10 were written **after the rules were frozen**, run once, and not tuned afterwards. Two scenarios is far too few to claim an accuracy rate. They are a first honest check; many more are the next step.
- Evidence recall is reported two ways. A report that cites the right metric series at a different minute than the answer key scores 0.57 on exact record match and 0.96 when the series is enough.
- These numbers show the pipeline behaves as designed. They do not show it will find the cause of a real production incident.

Full tables: [`docs/eval/results.md`](docs/eval/results.md), or the **Evaluation** page in the app. Regenerate with `python -m app.evaluation --write`; a test fails if the committed results drift from the code.

## How it is checked

| Check | Where |
| --- | --- |
| 265 API tests against a real Postgres, including structural tests (nothing can run a real action without an approval record) | `apps/api/tests` |
| 57 web unit tests | `apps/web` |
| 31 browser tests on a desktop and a phone profile, plus axe WCAG 2.2 A and AA checks on five pages | `apps/web/e2e` |
| A Compose gate: health, a full approval drill (a viewer is refused, a responder cannot approve, an approver can), and a failure drill that stops the database | `scripts/gate.sh` |
| GitHub Actions runs all of it on every push | `.github/workflows/ci.yml` |

Mutation checks were run by hand at each phase (for example, letting any role approve, or letting the verifier accept unknown IDs) to confirm the tests catch the break.

```bash
cd apps/api && pytest                      # needs the Compose db: docker compose up -d db
cd apps/web && npm test && npm run e2e     # unit tests, then browser tests
scripts/gate.sh                            # the full local gate
```

## Repository map

```
apps/web        Next.js interface and the replay demo (data/replay holds recorded runs)
apps/api        FastAPI service, LangGraph investigation graph, tools, verifier, approvals
  app/agent     graph, prompts, verifier, offline generators
  app/analysis  rule-based baseline and timeline
  app/scenarios the ten synthetic incidents (8 development, 2 held out)
infra/db        Postgres init
scripts         the local gate and the demo recorder
docs/decisions  one plain-English note per phase: what was chosen and why
docs/eval       measured results
docs/report     the technical report (PDF) and the script that builds it
docs/reference  the original brief and design tokens
```

Start with the decision notes: [001 foundation](docs/decisions/001-phase-0-foundation.md), [002 data and tools](docs/decisions/002-phase-1-data-and-tools.md), [003 baseline and timeline](docs/decisions/003-phase-2-baseline-and-timeline.md), [004 router, graph, verifier](docs/decisions/004-phase-3-router-graph-verifier.md), [005 retrieval, approvals, audit](docs/decisions/005-phase-4-rag-approvals-audit.md), [006 interface and replay demo](docs/decisions/006-phase-5-ui-and-replay-demo.md).

## Honest limits

- The web app replays recorded runs. It is **not wired to the live API**; the API runs under Compose and is tested, but the screens read fixtures.
- **No model has ever produced text in this project.** There is no key. The Gemini path is built and tested only against scripted stand-ins, so real model behaviour is untested.
- Retrieval uses a hashing embedder. It is lexical, not semantic, and the right runbook sometimes wins narrowly.
- The role switcher is a demo aid, not authentication. The live API reads roles from a header and enforces them, but there is no identity provider.
- Approved actions run through a simulator.
- A valid evidence ID proves a record exists, not that it supports the claim. The verifier catches invented citations, not wrong ones.
- Checked in Chrome at 375px and above, and with axe. Not tested on a physical phone, Safari or Firefox.

## Re-recording the demo

```bash
cd apps/web && npm run build && cp -R .next/static .next/standalone/.next/static
PORT=3140 HOSTNAME=127.0.0.1 node .next/standalone/server.js &
BASE=http://127.0.0.1:3140 node scripts/record-demo.mjs      # 4K screenshots
cd ../../scripts/demo/video && npm install && npm run render  # demo-4k.mp4 and demo.gif, needs ffmpeg
```

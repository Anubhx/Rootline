# 006. Phase 5: the interface, and a replay demo anyone can open

## What was built

A full interface over the investigation pipeline, designed for a phone and a desktop:

- **Incidents** (home): a short "start here" panel, then a filterable list. A table on wide screens, cards on phones.
- **Incident workspace**: the hour before the alert as stacked charts on one shared time axis, with deploys and the alert marked, a service map, and the changes in the window.
- **Investigation**: three regions on a wide screen (steps, report, evidence), three tabs on a phone. The run plays back step by step, then the report appears.
- **Evidence drawer**: every claim carries numbered citations. A click opens the raw record in a side panel (a bottom sheet on a phone).
- **Approval**: a write action shows its risk and rollback path. Viewers and responders see "waiting for an approver". An approver must give a reason. The decision lands on an audit trail.
- **How it works**, **Health**, search (Ctrl or Cmd + K), a designed not-found page, an error page and loading states.

## Why a replay, not the live API

The public demo has to run on Vercel, which cannot host the API and a Postgres with pgvector. So the web app serves **recorded runs**: `python -m app.export_replay` runs the real offline pipeline on each of the eight scenarios and writes JSON into `apps/web/data/replay`. The UI reads those files.

This is stated on screen (sidebar, phone menu, investigation header, Health page) and in the About page. Three things keep it honest:

1. The fixtures come from the pipeline, not from hand-written text. A test in the API suite regenerates them and fails if the committed files differ, so the demo cannot drift from the code.
2. A test confirms no fixture contains the scenario's hidden answer (`cause_category`, key record IDs).
3. A test confirms every evidence ID a fixture cites can be opened.

What is **not** done: the UI is not wired to the live API. The API (Phase 4) runs under Docker Compose and is tested, but the screens read the fixtures. Wiring them is a separate piece of work and is listed as a limit.

## Design choices

The brief said "today's trend, not AI slop". The rules in CLAUDE.md already rule out the usual shortcuts (gradients, glass, emojis, shadows), so the character comes from other places:

- **Type and density.** IBM Plex Sans for prose, Plex Mono for IDs, times and numbers. A dense table, small uppercase section labels, tabular numerals.
- **One idea, made visible.** Claims are footnoted like a paper. The number is the interaction. Nothing else on the page competes with it.
- **Honest charts.** Small multiples on a shared axis. Missing telemetry is a hatched "No data" region, never a flat line. A baseline band shows what "normal" meant to the code.
- **Status is icon plus word** everywhere. Confidence is three pips and the word Low, Medium or High, with the reason beside it. No percentages.
- **Inconclusive is designed**, not an error state: its own tinted card and a sentence saying it is a valid outcome.
- **Motion is small and optional.** Sections ease in; the step list spins one icon. `MotionConfig reducedMotion="user"` and a media query switch it all off, and the playback skips straight to the result.

Colour stays in `globals.css`. Three tokens were added there (a quiet tint each for critical, warning and success, plus a darker critical text colour that passes contrast on the tint, plus an overlay colour). The blur shadcn puts behind dialogs was removed because the design system forbids glass. A script fails the build if a hex value appears in a component.

## Layout decisions worth knowing

- The investigation screen is three columns only from 1280px. Between 1024 and 1279 it is two (steps, then report with evidence beneath), because the 224px sidebar leaves too little room for three. Below 1024 it is tabs. This was found by looking at the screen at 1024px, not by following the spec's width.
- The first paint is the phone layout and desktop switches by CSS, not by JavaScript, so there is no flash of the wrong layout.
- An unknown incident returns a real 404. Left to the page, Next streams the not-found UI after sending 200. A small `proxy.ts` rewrites unknown slugs so the status is right.
- `/health` reads `API_URL` at request time. Without that, Next freezes the value at build time and the page would say "No API connected" even inside Compose.

## How it was checked

| Check | Result |
| --- | --- |
| API tests (pytest, real Postgres) | 256 pass |
| Web unit tests (Vitest) | 57 pass |
| Browser tests (Playwright, production build, desktop and phone) | 27 pass, 1 skipped by design (a desktop-only keyboard shortcut) |
| Accessibility (axe, WCAG 2.0/2.1/2.2 A and AA) on four pages, serious or critical only | 0 violations |
| Mutation: let a responder approve | caught by a test; code restored |

The browser tests found real problems the unit tests could not: low text contrast on the SEV1 badge and a few small labels, a 404 that returned 200, and role names that were lowercase in the DOM. All were fixed, then re-run.

`@playwright/test` and `@axe-core/playwright` were added as **dev-only** dependencies (the Phase 5 gate names Playwright; axe is how WCAG is checked). Neither ships to users. The tests use the Chrome that is already on a developer machine and on GitHub's runners, so no browser is downloaded.

One retrieval bug was fixed on the way: runbook search was building its query from the summary plus every service name, and since every dependency is a service, unrelated runbooks scored well. The query is now the code-written summary alone, and a new test requires the expected runbook to rank first for all eight scenarios.

## Honest limits

- The UI replays; it does not call the live API.
- No model produced any text in these recordings. The Gemini path is built and tested only with scripted stand-ins, because no API key exists in this project.
- The role switcher is a demo aid. The live API enforces roles on the server.
- Visual review was done at 375px and 1024px in the in-app browser and through the Playwright runs. It has not been done on a physical phone or in Safari or Firefox.
- Charts have a data-table fallback and an accessible summary, but a screen-reader user hears a summary of the chart, not each point.

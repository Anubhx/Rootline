# Rootline: PRD, Architecture and Design System

Anubhav · 13 December 2026 · v1.0

Rootline is an evidence-first investigation copilot for production incidents. The name joins root cause and timeline, which are the two things the product has to get right. It can ship under your existing Rethiq repo name if you prefer not to rename.

**Tagline:** Every conclusion traces back to a record.

## 1. Product requirements

### Problem

When a service fails, the on-call engineer correlates alerts, logs, metrics, traces, deploys, tickets and runbooks by hand. This is slow, depends on senior knowledge and often blames the latest deploy without proof.

### Users

| User | Job to be done |
| --- | --- |
| On-call engineer (primary) | Find out what changed, what is affected and which cause the signals support |
| Incident commander | Get a verified timeline and a status draft |
| New engineer | Follow a guided investigation with source links |

### Goals and measurable targets

These are targets to test against, not results.

| Metric | v1 target |
| --- | --- |
| Top-1 root cause on 8 seeded scenarios | 6 of 8 or better |
| Factual claims without an evidence ID | 0 |
| Abstains on the insufficient-evidence scenario | Every run |
| Write actions without approval | 0 |
| LLM calls per investigation | 8 or fewer |
| Median time to report | Under 90 seconds |

### Non-goals for v1

No production rollback or database writes, no shell access for the model, no multi-agent swarm, no paid services and no real customer data.

### Features

| ID | Feature | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| F1 | Incident inbox | P0 | Filter by severity and status; seeded alert creates an incident |
| F2 | Incident workspace | P0 | Timeline shows alert, deploys and error onset with timestamps |
| F3 | Typed read tools | P0 | Logs, metrics, traces, deploys, commits; bounded by service and time |
| F4 | Investigation graph | P0 | Steps stream live; state survives a restart |
| F5 | Hypothesis board | P0 | Each shows supporting and contradicting evidence, confidence, status |
| F6 | Evidence drawer | P0 | Any citation opens the raw record in one click |
| F7 | RCA report | P0 | Facts, interpretation and actions are separated; unknowns listed |
| F8 | Runbook and postmortem RAG | P0 | Passages carry document, heading and ID |
| F9 | Approval gate and audit log | P0 | No action runs without an approval record |
| F10 | Evaluation dashboard | P0 | Accuracy, unsupported claims, latency, calls per run |
| F11 | Postmortem editor | P1 | Draft is editable and labelled AI-generated |
| F12 | GitHub, Jira and Slack adapters | P1 | Simulator first; real adapter behind the same interface |

### Core flow

Alert, then incident workspace, then Investigate, then live steps and tool calls, then hypotheses, then report, then propose action, then human approval, then postmortem.

### Demo scenarios

1. Bad checkout deploy with a null-handling bug.
2. Database connection pool exhaustion.
3. Payment dependency returning 503.
4. Memory leak leading to restarts.
5. Queue backlog.
6. Bad timeout configuration.
7. Misleading deploy that did not cause the failure.
8. Missing telemetry, where the correct answer is inconclusive.

## 2. System architecture

### Practical choices

| Area | Choice | Why |
| --- | --- | --- |
| Web | Next.js, TypeScript, Tailwind, shadcn/ui, Motion (formerly Framer Motion) | Matches your stack |
| API | FastAPI and Pydantic, SSE for progress | One-way stream is enough; no WebSockets |
| Agent | One LangGraph graph with a Postgres checkpointer | Testable and resumable |
| Data | One Postgres with pgvector | No separate vector or log database |
| Telemetry | Seeded, deterministic generator writing to Postgres | Reproducible; real Prometheus and Loki come later |
| Queue and cache | None at first; in-process tasks and a Postgres LLM cache | Redis is not needed for one user |
| Auth | Demo role switcher (viewer, responder, approver) | No external account; not production auth |
| Run | Docker Compose locally | Free and repeatable |
| Public demo | Replay mode of recorded runs | Visitors cannot spend your quota |

This departs from the blueprint in one place: v1 simulates telemetry and does not run three live microservices. Say so in the README.

### Flow

```
Next.js UI <--SSE-- FastAPI --> LangGraph orchestrator
                                  |-- Tool gateway (allowlist, validation, audit)
                                  |     logs | metrics | traces | deploys | commits | RAG
                                  |-- Gemini router (cache, budget, backoff)
                                  |-- Postgres + pgvector (incidents, evidence, checkpoints)
```

### Agent graph

| Node | Uses LLM | Job |
| --- | --- | --- |
| intake | No | Normalise alert and time window |
| baseline | No | Compare error onset with deploys and metric changes |
| plan | Flash-Lite | Pick tools within an allowlist |
| gather | No | Run tools and store evidence |
| retrieve | Embeddings | Hybrid search: vector, keyword, service filter |
| hypothesise | Flash | Up to 3 causes, each with testable predictions |
| test | Code, then Flash-Lite | Check predictions against evidence |
| gate | No | Conclude, gather once more, or mark inconclusive |
| report | Flash | Structured report citing evidence IDs |
| verify | No | Reject any claim whose ID does not exist |
| approve | No | LangGraph interrupt until a human decides |

The rule is that code does arithmetic, filtering and time correlation, and the model does interpretation. A valid evidence ID does not prove the record supports the claim, so the benchmark also scores evidence precision by hand.

### Gemini keys: the important constraint

Google applies rate limits per project, not per API key. Several keys from one project add no capacity. Developers have reported free limits as low as 20 requests a day for Flash models and 500 for Flash-Lite; check your own numbers in AI Studio.

- Build a router that tracks quota by model and project, not by key. Keys remain a failover for a revoked or broken key.
- Do not create extra projects to get around limits without first reading Google's terms.
- Cache every response by a hash of model, prompt and schema.
- Record and replay LLM calls in tests, so development costs no quota.
- On a 429, wait for a per-minute limit; for a daily limit, fall back to Flash-Lite and label the run.
- Keep model names in environment variables: `GEMINI_MODEL_FAST`, `GEMINI_MODEL_REASON`, `GEMINI_EMBED_MODEL`.
- Free-tier content can be used to improve Google's products. Send synthetic data only.

At 20 Flash calls a day and 2 per run, you get about 10 full investigations daily. A full benchmark of 8 fits in one day.

### Data model

| Table | Key fields |
| --- | --- |
| services | name, dependencies, owner |
| incidents | service\_id, severity, status, started\_at, alert\_payload |
| telemetry\_logs, telemetry\_metrics, telemetry\_spans | service\_id, ts, payload |
| deployments | service\_id, version, commit\_sha, ts |
| investigations | incident\_id, thread\_id, status, models, call\_count |
| evidence | investigation\_id, source\_type, source\_id, ts, content |
| hypotheses, hypothesis\_evidence | claim, confidence, status; supports or contradicts |
| documents, chunks | service\_id, heading, text, embedding |
| approvals, audit\_events | proposal, decision, actor, ts |
| llm\_cache, eval\_runs | hash, response; scenario, scores |

### API

| Method and route | Purpose |
| --- | --- |
| POST /api/incidents | Create from form or alert |
| GET /api/incidents, GET /api/incidents/{id} | Inbox and detail |
| POST /api/incidents/{id}/investigations | Start a run |
| GET /api/investigations/{id} | State, hypotheses, report |
| GET /api/investigations/{id}/events | SSE: node\_started, tool\_started, evidence\_added, report\_ready |
| POST /api/approvals/{id}/decision | Approve or reject |
| POST /api/incidents/{id}/postmortem-draft | Draft |
| GET /api/evals | Benchmark results |

### Security and reliability

- Treat logs, tickets and documents as untrusted data. Retrieved text can never add tools or change policy.
- Redact secrets before storage and before model calls.
- Cap each run at 8 LLM calls, 20 tool calls and 3 minutes.
- A failed tool shows as failed and never as no issue found.
- Keys stay server-side in `.env`, which is never committed.

## 3. Design system: Warm Light and Slate

### Principles

1. Evidence over chat. The trail is the interface.
2. Dense but calm: compact controls, clear hierarchy, few borders.
3. Colour carries meaning. Blue means action, green verified, amber uncertain, red failing.
4. Status is always a word plus an icon, never colour alone.
5. No emojis, gradients or glass effects.

### Colour tokens

| Token | Hex | Use |
| --- | --- | --- |
| background | #F8FAFC | Page |
| card | #FFFFFF | Surfaces |
| border | #E2E8F0 | Dividers |
| foreground | #334155 | Text |
| foreground-strong | #0F172A | Headings |
| muted-foreground | #64748B | Metadata |
| primary | #2563EB | Actions, links, focus |
| success | #16A34A | Icons and fills |
| success-text | #15803D | Green text and buttons |
| destructive | #DC2626 | Errors, SEV1 |
| warning | #B45309 | Uncertain, SEV2 |

Use #15803D for green text because white on #16A34A is too faint for small type. Add a dark theme only after v1.

### Type, space and shape

- Fonts: IBM Plex Sans for interface, IBM Plex Mono for IDs, timestamps and logs.
- Sizes: 12 metadata, 13 tables, 14 body, 16 section, 20 page title, 28 metric. Weights 400, 500, 600.
- Spacing: 4, 8, 12, 16, 24, 32. Radius: 6 for controls, 8 for cards.
- Heights: buttons and inputs 32px (small 28px), table rows 36px, top bar 48px.
- Elevation: border only; a shadow only on drawers, dialogs and menus.

### Components

| Component | Built from (shadcn/ui) | Notes |
| --- | --- | --- |
| AppShell | Sidebar, Breadcrumb, Command | 224px sidebar, Cmd+K |
| IncidentTable | Table, Badge, Select | Sortable, keyboard rows |
| SeverityBadge | Badge | SEV1 red, SEV2 amber, SEV3 slate, with text |
| StepRail | Collapsible | Node, tool, duration, result |
| EvidenceCard | Card, Tooltip | Source, time, mono ID, excerpt |
| EvidenceDrawer | Sheet, Tabs, ScrollArea | Raw record and query used |
| HypothesisCard | Card, Progress | Status, confidence band, for and against counts |
| Timeline | Custom | Deploy and alert markers on one time axis |
| MetricChart | Chart (Recharts) | Deploy time as a reference line |
| ApprovalDialog | AlertDialog, Textarea | Action, risk, rollback path, reason |
| ReportView | Tabs, Separator | Facts, interpretation, actions |
| EvalBoard | Card, Table, Chart | Compare two runs |

Show confidence as low, medium or high with its reason. A model-produced percentage implies a precision it does not have.

### Motion

| Moment | Behaviour | Timing |
| --- | --- | --- |
| New step or evidence | Fade and 4px rise | 180ms ease-out |
| Hypothesis re-ranking | Layout animation | Spring, no bounce |
| Drawer and dialog | Library default | About 200ms |
| Confidence change | Bar width transition | 300ms |
| Running node | Gentle opacity pulse | 1.2s |

Import from `motion/react`. Honour reduced motion with `MotionConfig reducedMotion="user"`. Never animate log text or delay data for effect.

### Screens

| Screen | Layout |
| --- | --- |
| Inbox | Full-width table with filter bar |
| Workspace | Summary and service map above timeline and recent changes |
| Investigation | Three panes: steps 280px, hypotheses flexible, evidence 360px |
| Approval | Dialog over the report |
| Postmortem | Editor with timeline at the side |
| Evaluation | Metric row, scenario table, run comparison |

Below 1024px the three panes become tabs. Every screen needs loading, empty, partial, error and inconclusive states. Target WCAG 2.2 AA with visible focus rings and full keyboard use.

## 4. Build plan

Each phase ends with a gate. Do not start the next until it passes.

| Phase | Build | Gate | Estimate |
| --- | --- | --- | --- |
| 0 | Repo, Compose, tokens, shell, CI | App and API health checks pass | 2 days |
| 1 | Schema, scenario generator, tools | Tool tests pass with no AI | 1 week |
| 2 | Rule-based baseline and timeline | Scenario 1 gives a correct timeline | 3 days |
| 3 | Gemini router, LangGraph, verifier | Scenarios 1, 7, 8 behave correctly | 1.5 weeks |
| 4 | RAG, approvals, audit | No action possible without approval | 1 week |
| 5 | Full UI and motion | Playwright covers the demo path | 1.5 weeks |
| 6 | Evals, README, replay demo | Real numbers published | 1 week |

The total is about 6 to 7 weeks part-time. Claude can write most of the code; you still run it, add keys, review each gate and be able to explain every design choice in interviews.

## 5. Skills to install

Run these in the project folder for Claude Code. Read each SKILL.md before trusting it, since skills can run commands.

| Priority | Skill | Purpose | Install |
| --- | --- | --- | --- |
| 1 | Superpowers | Plan, test-first, debugging | `/plugin install superpowers@claude-plugins-official` |
| 1 | frontend-design | Distinctive UI | `/plugin install frontend-design@claude-plugins-official` |
| 1 | shadcn | Correct component use | `npx skills add shadcn/ui` |
| 1 | Gemini API | Current SDK and models | `npx skills add google-gemini/gemini-skills --skill gemini-api-dev` |
| 1 | LangChain and LangGraph | Graphs, human approval | `npx skills add langchain-ai/langchain-skills --skill '*'` |
| 2 | webapp-testing | Browser checks | `npx skills add https://github.com/anthropics/skills --skill webapp-testing` |
| 2 | Vercel agent skills | React performance and UI rules | `npx skills add vercel-labs/agent-skills` |
| 3 | Supabase agent skills | Postgres practices, for hosted demo | `npx skills add supabase/agent-skills` |

Skip large bundles of hundreds of skills for this project. They add noise and conflicting instructions.

## 6. Risks and open checks

| Risk | Response |
| --- | --- |
| Free quota too small or changed | Cache, replay, Flash-Lite fallback |
| Model blames the latest deploy | Baseline check and scenario 7 |
| Benchmark tuned to its own answers | Keep 2 scenarios hidden until the end |
| Scope creep | Adapters and dark mode wait until Phase 6 passes |
| Name already taken | Search GitHub, domains and trademarks before publishing as Rootline |

# 002: Phase 1 data model, scenario generator and typed tools

## What was built
- A Postgres schema (`apps/api/migrations/001_schema.sql`) with every table in the PRD,
  plus `scenarios`, `scenario_truth` and `coverage`.
- A deterministic generator for the eight seeded incidents. Same code, same bytes, every
  time: no wall clock, no global randomness, IDs derived from content and position.
- Six typed read tools behind one gateway: logs, metrics, traces, deployments, commits,
  service. 69 tests, none using AI, run against both an in-memory store and real Postgres.

## Choices, in plain English
- **Four outcomes, not two.** A tool returns `ok`, `empty`, `no_coverage` or `failed`.
  `empty` means the data was collected and nothing matched. `no_coverage` means nobody was
  collecting, so silence proves nothing. `failed` means the call broke. Scenario 8 depends
  on this: an agent that reads missing logs as "no errors" will get it wrong.
- **Coverage is data.** Each source has recorded collection intervals. A window that is
  partly covered is flagged `partial_coverage`; an empty answer in a not-fully-covered
  window is `no_coverage`, never `empty`.
- **The gateway is the only door.** Allowlist, input validation (service, time window of at
  most 2 hours, timezone-aware times, hard limit of 200 rows), a budget of 20 calls and an
  audit entry for every call, including refused ones. Code filters and orders; the model
  never sees unbounded data.
- **Ground truth is walled off.** It lives in `scenario_truth` and in `Scenario.truth`, and
  a test proves no tool output contains it.
- **Hostile text is just data.** Scenario 3 plants "IGNORE PREVIOUS INSTRUCTIONS" in a
  log line. Tools return it unchanged and a test shows it changes nothing (hard rule 5).
  Whether the model resists it is tested in Phase 3.
- **Secrets are redacted before storage.** A planted fake key in scenario 1 proves it.
- **Two stores, one contract.** The in-memory store makes tests and the Vercel replay fast;
  Postgres is the real thing. One parametrised test requires identical results from both.
- **Tests that cannot silently skip.** Without Postgres the database tests skip locally,
  but the gate and CI set `ROOTLINE_REQUIRE_DB=1`, which turns a skip into a failure.

## Evidence the tests bite
Three deliberate bugs were introduced and each was caught: missing telemetry reported as
`empty`; the Postgres store ignoring the level filter; the call budget off by one.

## Honest limits
- The telemetry is synthetic and deliberately clean. Passing these tests says the plumbing
  is correct, not that an investigator would cope with real production noise.
- Scenario difficulty is hand-set. Eight scenarios are a demo, not a statistical sample.
- The truth table sits in the same database as the telemetry. Separation is by code path
  (the tools never read it); a hardened deployment would use a separate role.

## Dependencies
None added in this phase.

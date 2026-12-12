# 005: Phase 4 runbook retrieval, approvals and audit

## What was built
- **Retrieval**: a synthetic corpus of 12 runbooks and postmortems (one deliberately stale),
  indexed into pgvector, searched by vector similarity plus IDF-weighted keywords, filtered
  by service. Retrieved passages become citable evidence (`chunk:...`).
- **Approvals**: a write action is first a proposal. The graph pauses on a LangGraph
  `interrupt`; an approval record decides; only then does the single code path that performs
  actions run it, once.
- **Audit**: every tool call (including refused ones), proposal, decision and execution is
  recorded with who did it.
- **Roles**: viewer, responder, approver, chosen by header. Viewers read; responders start
  investigations; only approvers decide. This is a demo role switcher, not authentication.
- 49 new tests (221 in total).

## Choices, in plain English
- **No action without an approval, by structure and by test.** `perform` (the call that
  changes anything) exists in one file. A test walks every source file and fails if anything
  else calls it. Behavioural tests then cover the rest: execute before a decision fails;
  rejected never runs; approved runs once; a second resume does not run it again; a stray
  resume with everything pending performs nothing.
- **Only approvers decide, and must give a reason.** Responders and viewers get 403. A
  decision cannot be changed.
- **The graph really pauses.** After the report is verified, a run with a write action stops
  at `awaiting_approval`. The last decision resumes it from the saved checkpoint, so a
  server restart in between loses nothing.
- **Inconclusive runs propose no write action**, so there is nothing to approve (scenario 8).
- **Retrieval queries are built from code-generated summaries, never raw log text.** Scenario 3's
  logs say "roll back checkout". A probe showed such text pulls the rollback runbook closer; a
  test pins that the payments runbook is retrieved first instead.
- **Stale documents stay visible but rank lower and are flagged**, with the replacement named.
  Hiding them would hide that an old procedure exists; showing them unflagged would be worse.
- **Nonsense retrieves nothing.** Below a minimum score the answer is an empty list, not a
  confident wrong runbook.
- **Audit entries are redacted** and the audit table is not tied to runs by foreign key, so it
  outlives them.

## Things found by looking, not by the first test run
- Retrieval ranked the wrong document for two cases. Cause one: the service filter excluded the
  runbook of the failing dependency. Cause two: Postgres's built-in text ranking does not weight
  rare words, so a long chunk of common words beat the right one. Fix: keyword scoring is now
  shared code (rare words count more) used by both retrievers, with pgvector for similarity.
- The `bad_deploy` runbook wins by a narrow margin (0.20 against 0.19 for a postmortem of the
  same class of incident). I did not tune the query toward it. Phase 6 reports hit rates as measured.

## Evidence the tests bite
Four deliberate bugs, four failures: `execute` ignoring the decision; any role able to decide;
the graph not pausing; viewers able to start runs.

## Honest limits
- The embedder is lexical (hashed words), not semantic. It is offline and free, and it cannot
  match "database is full" to "pool saturated" by meaning. A Gemini embedding model is the planned
  drop-in (`GEMINI_EMBED_MODEL`); that path is not implemented or tested.
- Actions are performed by a simulator that changes nothing real. The adapter interface is where
  GitHub, Jira or Slack would go.
- Roles come from a request header, so anyone can claim to be an approver. Real deployments need
  real authentication; this project does not claim it.

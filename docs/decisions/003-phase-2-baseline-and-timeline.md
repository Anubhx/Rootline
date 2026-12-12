# 003: Phase 2 rule-based baseline and timeline

## What was built
- `detect_onset`: finds where a metric leaves its normal range.
- `run_baseline`: a deterministic investigator that uses the Phase 1 tools (13 to 16 calls
  of the 20 allowed), applies a fixed order of rules, and returns a finding, the causes it
  set aside, a timeline and the list of records it saw.
- `build_timeline`: turns the facts into one ordered story (deploy, onset, first error,
  restart, telemetry gap, alert).
- 36 new tests (105 in total). No model is involved anywhere in this phase.

## Why a rule-based baseline at all
1. It is the number the model-driven graph in Phase 3 has to beat. Without it, "the AI
   works" has nothing to be compared with.
2. It computes the facts (onset times, gaps in minutes, ratios). Hard rule 1 says code does
   arithmetic and the model only interprets, so the code has to exist first.
3. It lets the public demo show a real investigation without spending Gemini quota.

## Choices, in plain English
- **Timing is a lead, not a verdict.** A deploy before a failure is listed as a candidate
  and then tested: did a dependency fail first or at the same time? Did the commit touch
  code that could matter? In scenario 7 the deploy touched only a README and a stylesheet,
  and payments started failing at the same minute as checkout, so the deploy appears under
  "set aside" with the reason, and on the timeline as something that happened.
- **Blind means inconclusive.** If the failing service has no telemetry in the last 10
  minutes before the alert, or a tool call failed, the baseline stops and says so. A missing
  record is never read as a healthy system (hard rule 3). The tempting deploy is listed as
  "not enough", never as the cause.
- **Confidence is counted, not felt.** High means three or more independent signals from
  three or more kinds of record. Medium means two. Anything contradicted or thin is low.
  Each finding carries the reason for its band, in words.
- **Onset detection is plain arithmetic.** A change must clear 6 times the normal noise
  (median absolute deviation) and a 25% floor, and hold for two points. A single spike is
  ignored. The "normal" window is the first 12 minutes of the hour before the alert.
- **Every timeline entry and every finding cites records the tools returned.** A test fails
  if an entry cites an ID the investigator did not actually see.

## Something found by reading the output, not by a test
With a 30 minute "normal" window, the memory leak (starting at minute 15) contaminated its
own baseline and the onset was reported four minutes late, so the finding missed the deploy
that started it. All tests still passed. Shrinking the window to 12 minutes fixed it, and a
test now covers the link between that deploy and the growth. The trade-off is stated in the
code: a problem that starts inside the first 12 minutes of the lookback cannot be seen.

## Evidence the tests bite
Three deliberate bugs, three failures: disabling the "dependency failed first" check (5
tests failed), widening the telemetry-gap tolerance to 10 hours (scenario 8 failed), and
letting a failed log tool still produce a verdict (the failed-tool test failed).

## Honest limits
- **This is a regression result, not a measurement.** The rules were written while looking
  at the eight scenarios. The baseline names the right cause in 8 of 8, which proves the
  rules are internally consistent and says little about unseen incidents. Phase 6 adds two
  scenarios written after the rules were frozen, and reports those separately.
- Rules are checked in a fixed order, so a scenario that matches two rules is decided by
  position. Real incidents often have more than one contributing cause.
- Only the alerting service and its direct dependencies are examined.

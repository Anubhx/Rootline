# 007. Phase 6: measured results, the README, and the recorded tour

## What was built

- **An evaluation runner** (`python -m app.evaluation`) that runs the pipeline on every scenario and compares each answer to the scenario's hidden truth. Output: `docs/eval/results.md` and `.json`, and an **Evaluation** page in the app.
- **Two held-out scenarios** (9 and 10) in `app/scenarios/heldout.py`.
- **A README** with a recorded tour (GIF and MP4), phone screenshots, the architecture, the measured results and an honest list of limits.
- **The recording tooling**: `apps/web/scripts/record-demo.mjs` drives the real app and `scripts/demo/compose.py` turns the screenshots into a GIF with a zoom-in on every click.

## The measurement, and why it is built this way

Scoring is done by code. Nothing is judged by a model, and in this project no model was called at all.

**Two groups, never blended.** Scenarios 1 to 8 were used to build the rules. A perfect score there is a regression check; it would be alarming if it were not perfect. Scenarios 9 and 10 were written after the rules were frozen, run once, and not tuned afterwards.

What the two held-out scenarios are: a pool exhaustion with a docs-only deploy in the middle of it (a decoy placed close to the onset), and a bad deploy whose errors build slowly, starting three minutes after the deploy and rising gradually. Both are natural variations on cases the rules already handle, which is the point of a first held-out check.

**Result, as it came out:** both were answered correctly with the right culprit, the right runbook ranked first, no decoy blamed. I want to be plain about what that means. Two scenarios cannot support an accuracy rate. A rules engine that gets 2 of 2 on two scenarios its author wrote is a weak signal, because the author's idea of "a natural variation" is shaped by what the rules do. The next step is many more scenarios, ideally written by someone else.

**Metrics that matter more than accuracy:**

- *Conclusive and wrong* is the costly failure. It is zero in both groups.
- *Decoy blamed* counts a misleading record being named as the cause. Zero in both.
- *Inconclusive handled* checks that scenario 8 returns inconclusive with no interpretation, rather than a guess.

**A metric choice worth knowing about.** The first version scored evidence recall by exact record ID. The answer key names one arbitrary minute of a metric series (for example the queue depth at minute 45), while the report cites the same series at other minutes. By exact ID the queue-backlog scenario scored 0.00, though the report had the right evidence. I added a second measure that counts the right metric series, and report both: 0.57 by exact ID, 0.96 by series. Reporting both is deliberate. Changing which one headlines after seeing the numbers would be the wrong kind of flexibility, so neither replaces the other. The scoring rules for the answer, the culprit and the decoys were not changed.

**The scorer can fail.** A scorer that always says "correct" is worthless, so tests hand it wrong answers (a wrong category, a decoy named as the cause, a guess where the truth is inconclusive, a report with no citations) and require it to say so. Another test fails if the committed results differ from what the code produces now.

## The tour

The README GIF is recorded from the running production build, not drawn. The recorder clicks through the demo path and saves a screenshot before and after each click, with the click's position. The composer then eases the view in toward the click, glides a cursor there, shows a ripple, reveals the result, and eases back out, with a caption naming each step. It is 36 seconds and 6 MB. The same frames also produce a 1.6 MB MP4.

## A gap found while writing the report

Hard rule 6 says a run gets 8 model calls, 20 tool calls and 3 minutes. The first two were enforced and tested since Phase 3 and Phase 1. **The 3 minutes were not enforced anywhere.** I found this while checking each claim in the report against the code, and the README and About page had repeated it as if it were true.

It is now enforced. The run records a start time at intake. Before each model-assisted step (plan, hypothesise, report) the graph checks the clock; past 180 seconds it skips the model, uses the same offline generators it already falls back to, and records `time_limit` as a degraded stage with the reason, so a slow run is never mistaken for a clean one. The rules' answer is unaffected because it does not depend on the clock. Time spent waiting for a human to approve is not counted.

Three tests cover it with a fake clock (so none waits), including a control proving the model *is* used when there is time. Deliberately making the deadline never expire fails two of them. A limit: the check happens between steps. A single model call already in flight is not interrupted, and the Gemini client has no per-call timeout of its own that has been exercised.

## Honest limits

- The held-out set has two scenarios. That is a start, not a result.
- All scenarios are synthetic and written by the same author as the rules.
- The Gemini path has never run against a real model, so none of the numbers say anything about model behaviour.
- The Vercel deployment itself has not been done from this machine: it needs the owner to sign in to Vercel. The build is the same one the browser tests exercise.

## Later change: the tour is rendered with Remotion

`compose.py` is gone. `record-demo.mjs` now captures 4K screenshots, and `scripts/demo/video` animates them into a 4K MP4 and a smaller GIF for the README. The GIF is rendered without grain and at 1120px because a 4K GIF is far too large for GitHub to show. Remotion is a dependency of that folder only, so neither the app nor CI installs it. It is free for individuals and very small companies; larger companies need a licence.

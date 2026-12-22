# Redesign: critique of the current UI and what changes

Reviewed on the live demo at 1440px and 375px.

| # | Problem | Change |
| - | - | - |
| 1 | Home opens with a slogan, a "Start here" promo card and three big counts. On a phone the queue is below the first screen. A tool should open on the work. | Home is the queue. One short line points a first-time visitor to two incidents. |
| 2 | Incident titles are cut off in the table ("Bad checkout dep..."). The one thing you scan for is unreadable. | Titles wrap, never truncate. |
| 3 | The queue says nothing you can triage with beyond severity. | Show the last change before the alert and how long before, computed by code. |
| 4 | "Replay demo, synthetic data" is said three times. A 224px sidebar holds four links. | Top bar navigation, one replay notice. Pages get the width back. |
| 5 | Small spaced capitals label every block, and every block is a bordered card. It reads as a template. | Sentence-case headings, space and one rule instead of boxes. |
| 6 | After a run, the step log holds the first column while the proposed fix is far down the page. | Answer and pending approval first. The step log folds away. |
| 7 | "What the records show" is a flat bullet list. Order in time, the main question in an incident, is missing. | A timeline with minutes relative to the alert, each entry cited. |
| 8 | Nothing to take away. A responder has to retype the finding into chat. | "Copy summary" gives a plain-text handover with evidence IDs. |
| 9 | The incident page makes you read the chart to learn how bad it is. | Facts strip: peak value against the threshold, owner, last change. |

Not changed: tokens, IBM Plex, the evidence drawer, the approval rules, the replay data, the API.

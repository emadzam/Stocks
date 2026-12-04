# Session controls and activity verification

The user approved 60 seconds between completed cycles, 5 maximum cycles and
20 model requests per session, including Decision API requests. No dependency
change was needed. Controls are Run once, Start and Stop.

## December 3, 2026 recheck

Reused the existing session coordinator and installed Agents SDK. The approved
defaults remain 60 seconds after a settled cycle, 5 maximum cycles and 20
admitted model requests per session, including Decision API calls. All controls,
sequential execution, one completed assessment per candidate/cycle and activity
categories were already implemented; no duplicate controller was introduced.

`python -m unittest test_cycle_sessions -v`: all four tests passed. Added a check
that Stop wakes an actual 60-second interval immediately (without sleeping for
the interval), starts no second cycle and admits no extra calls. Existing checks
covered exact quota admission, serialization, active-session exclusion, failed
calls, a late slow response, duplicates and the real installed SDK Runner's
model boundary using a fake Model.

Restarted only the isolated test backend with `TEST_RESPONSE_DELAY=1` and
`TEST_DUPLICATE_DELIVERY=1`, then ran `node tests/sessions.cjs`:

| Running interface case | Observed result |
| --- | --- |
| Run once | 1 completed cycle, 8 admitted calls including 2 Decision API requests, 2 completed assessments, 2 duplicate deliveries logged |
| Start with 2-cycle test maximum | 2 sequential cycles, 16 admitted calls, 4 completed assessments |
| Start with a 4-call test quota | Exactly 4 calls, 1 cycle, status limit_reached; the final admitted Decision API result remained as 1 completed assessment and later narration was blocked |
| Stop during a slow request | No further admissions after Stop, 1 started cycle, 0 completed assessments; settled response logged late |

Scanner evidence and its corresponding assessment tool result were inspected
in the read-only activity log by cycle/capture ID. Screenshots under `docs/evidence`
were refreshed: `session-scanner-evidence.png`, `session-corresponding-result.png`,
`session-duplicate-delivery.png`, and `session-slow-stop.png`. Full local observed
states are saved in ignored `data/session-observed.json`.

The shortened 0.05-second interval, 2-cycle maximum and 4-call quota were test
settings only. These tests used synthetic saved evidence and a mocked provider,
not real provider latency, billing or duplicate network delivery. The normal
backend now has a configured key, but a real scanner session was not run in this
recheck. No dependencies, trading actions or production defaults changed.
Only tests and verification notes changed. Earlier observations follow.

## Implementation

Each session repeats the chosen frozen cutoff scan. Cycles run sequentially,
and the backend rejects another active session until the current one settles.
Maximum cycles is checked before starting a cycle. The interval begins after
the previous cycle's work and client cleanup finish. A fatal cycle failure
ends the session.

The model-provider wrapper admits and counts every SDK `get_response` call.
The shared Decision API uses the same guard. Counts are admitted attempts,
including failures, rather than successful assessments or Runner invocations.
Client retries are disabled. Rule and observation tools check stop/limit state
before starting; their local lookups are not model requests.

Stop records the request immediately, prevents new work, and interrupts an
interval wait. Existing provider requests are allowed to settle. Responses after
Stop or the agent-run deadline are logged as late and cannot become accepted
assessments. A completed assessment remains accepted if only a later narration
request is blocked. Terminal states distinguish completion, stopping, quota
exhaustion, failure and interruption.

Delivery identities use session/cycle/capture/tool. A repeated delivery is
recorded as duplicate. A separate primary key on session/cycle/capture preserves
one completed assessment. Late, failed and duplicate activity are separate rows.
No result is silently substituted for its earlier completed version.

The read-only log includes scanner evidence with capture IDs and the
corresponding tool results, chart times, choices and probabilities. State and
logs persist in SQLite. Refresh restores polling; restart marks unfinished
sessions interrupted without resuming provider calls.

## Observed mock-provider interface checks

The browser ran against a separate synthetic database and mock transport. The
provider delayed model responses by one second and repeated each assessment
delivery. These tests do not establish live OpenAI behavior.

| Check | Observed result |
| --- | --- |
| Run once | 1 cycle, 8 admitted requests, including 2 Decision API requests; 2 completed assessments |
| Start | 2 sequential test cycles at a 0.05-second test interval; 16 admitted requests; 4 completed assessments |
| Repeated delivery | Duplicate rows recorded; no additional completed assessment |
| Stop during slow response | No additional request admitted after the Stop response; only the first cycle started; no completed assessment; returning response logged late |
| Scanner compatibility | Selected WAIT and empty-candidate interface checks continued to pass |

The production defaults remain 60 seconds, 5 cycles and 20 requests. The short
interval is only a test setting. Request counts above are specific to the mock
model's turn pattern. Real models can require a different number of turns.

## Python checks

The tests cover serial cycle event order, rejection of another active session,
Decision API counting, and a hard four-call limit. The fourth allowed request
completes the Decision API assessment. A fifth narration request is blocked,
the completed assessment is retained, and no second cycle starts.

A separate controlled slow Decision API operation is stopped before delivery.
Its late BUY result does not overwrite an earlier completed WAIT assessment.
The same test records a provider failure and repeated delivery separately.
Another test runs the real installed SDK Runner over a fake Model implementation
to verify that the wrapper intercepts the SDK's actual model boundary.

All 19 Python tests passed. The post-change pip check found no broken
requirements. The installed dependency pins were unchanged.

## Evidence

- [Read-only scanner evidence](evidence/session-scanner-evidence.png)
- [Corresponding assessment tool result](evidence/session-corresponding-result.png)
- [Duplicate delivery log](evidence/session-duplicate-delivery.png)
- [Stop and late slow response log](evidence/session-slow-stop.png)

The ordinary backend still needs a configured API key for real model calls.
Actual provider timing, errors and billing behavior remain unverified.
The mock transport is confined to the test server.

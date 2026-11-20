# Session controls and activity verification

The user approved 60 seconds between completed cycles, 5 maximum cycles and
20 model requests per session, including Decision API requests. No dependency
change was needed. Controls are Run once, Start and Stop.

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

# Scanner and Decision Agent verification

The user approved the suggested defaults: complete, non-stale two-bar evidence
with a rising close; percentage increase descending with ticker ascending for
ties; limit 3; rule reader before chart assessment; chart time, choice,
probabilities, explanation and actual tool results displayed beside each chart.
No additional dependency change was needed.

## Recheck — December 3, 2026

Reused the installed SDK, existing Scanner Agent and Decision Agent; did not
duplicate the chart assistant logic. The previously approved defaults above
remain in effect, with a candidate limit of 3 unless changed in the UI.

Ran `python -m unittest test_scan_agents -v`: both tests passed. Expanded
validation checks rejected duplicate candidate IDs, invented/out-of-scan IDs,
incorrect ranking, ticker mismatch, lower-ranked selections outside the limit,
and an altered saved image. Alphabetical tie ordering passed. The selected
snapshot retained its saved numerical candle values. Rules ran before assessment.

Seeded the isolated database with `python -m tests.scan_fixture` and started
`python -m tests.scanner_server` on port 18774. The first browser attempt was
before startup completed and returned connection refused. After startup,
`node tests/scanner.cjs` passed: selected AAPL returned **WAIT**, probability
**0.8**, with chart time **2026-11-12T17:01:00Z**, and actual rule/assessment
outputs appeared beside its saved chart. A separate cutoff had no eligible
captures and displayed **No candidates selected**, with no decision cards.
Screenshots `scanner-selected-wait.png` and `scanner-no-candidates.png` were
refreshed under `docs/evidence`.

These are synthetic evidence and mocked model responses, explicitly labeled in
the UI and fixture. They verify SDK tool wiring, coordinator validation and
display binding; they are not real model-returned WAIT probabilities. The normal
backend now has a working key, as documented in Part 3 verification. A real
Scanner/Decision pipeline request was not made in this recheck; earlier real
chat/vision tests do not substitute for that separate provider observation.
No dependency change or trading action was needed. Only tests and verification
notes changed for this request. The older provider-pending section below is
historical and predates the configured backend key.

## Shared tools and backend checks

Scanner Agent uses `read_saved_watchlist`, registered as an SDK function tool.
Its structured output contains ticker, capture ID and a short observation for
each candidate. The backend independently recalculates eligibility and ranks,
rejects duplicate or mismatched IDs, rejects out-of-scan/ineligible captures,
and enforces the limit and returned order. It accepts an empty list.

For each validated selection, the backend retrieves the original saved PNG and
two bars by capture ID and verifies the image and evidence hashes. It constructs
a request-scoped snapshot. No model-supplied replacement image is accepted.
The Decision Agent reuses the chart assistant's existing rule reader, assessment
tool and Decision API. Dynamic tool enablement, disabled parallel tool calls,
and a completed-call order check enforce rules then assessment.

Each completed tool result is written under its own candidate/capture ID in
SQLite. The UI polls the run and displays those results alongside the matching
saved image. A decision's choice and probability are read directly from its
tool result, independently of the agent's explanation.

## Observed tests

Sixteen Python tests passed, including the existing market, strategy, chat and
capture checks. New checks cover percentage/ticker ranking, rejection of a wrong
ticker and an out-of-limit candidate, original snapshot retrieval, ordered tool
calls, selected WAIT, and an empty selection.

The running-interface tests used a separate synthetic database and a mock model
transport. All fixture observations and provider explanations are explicitly
labeled. They do not establish live provider behavior.

| Scenario | Observed result |
| --- | --- |
| Selected rising chart | Scanner selected AAPL, then AMZN, in percentage-increase order. |
| Selected AAPL decision | Original 17:01 UTC chart returned WAIT, probability 0.8. |
| Decision tool calls | read_workstation_rules completed before request_chart_assessment. Both appeared beside AAPL's own saved chart. |
| Empty scan | Cutoff 16:52 UTC preceded the fixture observations. Scanner returned an empty candidates list, the UI displayed “No candidates selected,” and there were no Decision Agent panels. |

The WAIT fixture's full probabilities were buy 0.1, sell 0.05, hold 0.05 and
wait 0.8, summing to 1. The clean chart fields and actual tool result matched.
The selected chart remained selected despite WAIT; it was not converted into a
BUY recommendation. No mismatch was observed in these mock-provider checks.

- [Selected chart with WAIT and its tool results](evidence/scanner-selected-wait.png)
- [Scan with no candidates](evidence/scanner-no-candidates.png)

The first Python test attempt had a malformed multi-context-manager test
statement. It was corrected; the final suite passed. The browser check passed
for both requested scenarios. GitHub Actions includes the mock-provider check.

## Provider verification pending

The normal backend has no API key configured. Real model selection, model tool
use and provider-returned probabilities remain unverified. The production
button uses the actual SDK runner and returns the missing-key error until a
backend key is configured. The test transport is confined to
`tests/scanner_server.py` and is never enabled by the normal application.

## Repeat

Seed `data/scan-test.sqlite3` with `python -m tests.scan_fixture`. Start the
mock-provider test service with `python -m tests.scanner_server`, then run
`node tests/scanner.cjs` using the installed Playwright/browser configuration.
The harness uses port 18774. The ordinary application continues to use port 8000.

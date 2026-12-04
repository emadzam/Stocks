# Part 4.1 verification

## Walkthrough checkpoints

- Startup choices were carried over from the conversation. The project is a
  local AAPL dashboard for the course, rooted in `stocks`. It uses the existing
  bundled Python 3.12, FastAPI, Vue, and Lightweight Charts. This walkthrough
  reused the installed packages and dependency manifests.
- FastAPI returned HTTP 200 with `{"status":"ok"}` at `/api/health`. In headless
  Edge, **Check connection** displayed `HTTP 200 · status: ok`. Vue and the API
  ran on the same localhost server.
- `/api/history` returned HTTP 200. All six fields matched each of the three
  supplied CSV rows. The browser rendered the synthetic chart and selecting
  2026-11-09 at 14:31 UTC showed open 102, high 104, low 100, close 101,
  and volume 850.
- With the feed disabled and a separate synthetic database, **Live** showed
  **Feed unavailable** and displayed the receipt-time field. **Replay**
  displayed the observation time and ended at $202.00. The browser reported
  no JavaScript errors.
- The follow-up `python probe.py` opened the Yahoo connection and subscribed
  to AAPL, then timed out after 20 seconds without an AAPL observation.
  The live capture and verification of Yahoo volume are pending.

## Earlier checks

- `python -m unittest -v` passed three checks covering duplicate handling, revisions, late arrivals,
  persisted data, replay, and unknown volume. The course's Prompt 7 example
  expects O/H/L/C of 100/103/100/101 and volume of 11.
- A headless Edge smoke test used a separate SQLite database with two
  synthetic AAPL observations and the Yahoo feed disabled. It verified
  the Feed unavailable label, the 15-share volume display, and a replay
  ending at $202.00 with no browser JavaScript errors.
- `python probe.py` subscribed to AAPL and timed out waiting for three updates
  after regular market hours on November 12, 2026. Live message receipt, field
  availability, and the live-source-to-chart demonstration remain unverified.

## Repeat the browser check

Use a Python environment with the project requirements and Node with Playwright
and a Chromium-compatible browser. Set `DASH_PLAYWRIGHT` to the installed
Playwright package path if it is outside Node's module search path. Set
`DASH_EDGE` to an installed browser executable to use it in place of
Playwright's bundled Chromium.

In PowerShell, from the project root:

```powershell
python -m tests.seed_browser
$env:MARKET_OFFLINE = '1'
$env:MARKET_DB = 'data/browser-test.sqlite3'
python -m uvicorn app:app --port 18766
```

In a second terminal, run `node tests/browser.cjs`. The test uses synthetic data
and does not contact Yahoo.

The final browser run passed. The UTC range from 17:00 to 17:01 replayed the
$201.00 candle and excluded the 17:01 observation. An earlier empty range showed
**No recordings yet**. The AAPL subscription was retried and again timed out
without an observation. The live SQLite database had zero observations and
zero candles at the time of the retry.

## Part 4.2 local implementation

Seven Python tests passed on November 19, 2026. The SMA check compares all
warm-up values, equal averages, and buy/sell crossovers against the supplied
hand calculation for closes 13, 10, 7, 13, 19, 7, 1. Pandas rolling means
independently match both SMA lines. Revealing bars incrementally matches
batch output. Prefix checks verify that future values do not change earlier
results, and unfinished candles produce no confirmed signal.

A known execution test fills a buy of 10 shares at $100 after the upward
crossover, then sells 10 at $110 after the downward crossover. It finishes
with $1,100 cash and $100 realized profit. Each valuation reconciles equity
with cash plus market value and with initial cash plus total P&L. A final
signal with no next bar remains pending.

The GitHub Actions workflow is prepared locally. Its remote execution and the
30–60 second Part 4.2 demonstration still need to be verified before submission.

The Part 2 headless Edge check passed for running the synthetic strategy,
displaying the indicator/account history, rejecting reversed SMA windows, and
retrieving the saved run through the API. The first browser attempt could not
identify the history selector by its exact label. Adding an explicit accessible
label corrected it, and the rerun passed. Existing Part 1 browser checks passed.

## Requested OpenAI SDK setup · November 19, 2026

CHECK used the running backend interpreter at
`C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1117-835-0_26.1117.835.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe`.
It reports Python 3.12.14. Backend startup uses the project `.deps` directory
through `PYTHONPATH`. Neither openai nor openai-agents is installed.
The baseline command `python -m pip check`, using that interpreter and
`PYTHONPATH=.deps`, returned `No broken requirements found.`

The read-only command `python -m pip install --dry-run --target .deps -r requirements.txt openai-agents==0.24.0 openai==3.52.0`
failed with ResolutionImpossible. The current project pins websockets==17.4,
while openai-agents==0.24.0 requires websockets>=15,<17. The separate requested
SDK pair resolves on Python 3.12, with websockets==16.1.1.

The student subsequently approved changing the websockets pin. A constraints
snapshot in `data/backend-constraints.txt` pins the existing project packages
other than websockets so an approved install can preserve their versions.
The recovery and final SDK verification results are recorded in
`docs/agent-setup.md`.

## Read-only agent verification

The approved SDK setup completed with openai 3.52.0, openai-agents 0.24.0,
and websockets 16.1.1. Imports and pip check passed, with no unrelated package
version changes. Eleven Python tests passed, including real SDK function-tool
invocation with mocked Decision API results and errors. Browser checks passed
for a real canvas PNG and candle payload, the backend missing-key error, and
the existing Part 1 and Part 2 flows. Provider calls, actual model tool
selection, and vision quality still require a real API run. Full commands and
recovery details are in `docs/agent-setup.md`.

## Conversation comparison

The three requested questions passed through the running interface with a mock
provider. Exact tools, choices, probabilities and both chart times were checked.
Chart screenshots confirm a change from the 17:00/$201 candle to 17:01/$202
before the new decision. Browser refresh and a real test-backend restart restored
the same history. New chat created separate history and reported no earlier
assessment. All 12 Python tests passed. Screenshots, limitations and reproduction
steps are in `docs/chat-verification.md`. Real provider testing remains pending
because no backend API key is configured.

## Recorded cutoff scan

Fourteen Python tests passed after the shared candle aggregation and scan
implementation. Both synthetic and actual-recording browser checks passed:
five ticker capture IDs, exact two-minute boundaries, saved PNGs, immutable
results after advancing Replay, rejection of image replacement, and restoration
after refresh. Synthetic data and its images are explicitly labeled.

Actual scan `365185ba-f9ea-4e78-808b-230addba1596` freezes cutoff
2026-11-19T23:45:00Z, with bar starts 23:43 and 23:44 UTC.
AAPL has both bars; MSFT, NVDA, AMZN and GOOGL have no recordings and are
flagged missing. Capture IDs, screenshot links, stale-threshold assumptions,
cutoff semantics and repeat commands are in `docs/scan-verification.md`.
No dependency change or model call was needed.

## Scanner and Decision Agents

Sixteen Python tests passed. Running-interface mock-provider checks passed for
a selected original chart returning WAIT with probability 0.8, ordered rule
lookup then assessment, per-chart tool results, and a valid scan with no
candidates. The backend rechecks selection eligibility, IDs, ranking and limits
before loading the original hashed snapshot. Defaults, screenshots, observed
outcomes and provider limitations are recorded in
`docs/scanner-agent-verification.md`. No new dependency was installed.

## Session controls and activity

The approved defaults are a 60-second interval, 5 cycles and 20 admitted model
requests, including Decision API calls. Run once, Start and Stop use one
serialized backend controller and a per-request SDK provider guard.

Nineteen Python tests passed, including a real SDK Runner with a fake Model,
exact hard limits, one completed assessment per candidate/cycle, duplicate
delivery, failed calls, and Stop during a slow response. Browser tests passed
for Run once (8 mock calls, including 2 Decision API calls), two sequential
cycles (16 calls and 4 assessments), duplicates, and a late response after Stop
with no new calls admitted. The selected-WAIT and empty-scan checks also passed.

The read-only activity log exposes scanner evidence and corresponding chart
tool results, with separate late, failed and duplicate categories. Commands,
semantics, mock-provider limitations and screenshots are in
`docs/session-verification.md`. No dependency change was needed.

## Final Part 4.2 submission checks

Recorded backtests reconstruct each minute using observations received by
its end, excluding later corrections. The historical-time regression and all
19 Python tests passed. The Part 2 browser check passed. A fixed recorded
sample is bundled for offline reproduction of the demonstrated 136-bar,
61-fill result. The 50-second demo was encoded and its duration verified.
Calculations, execution assumptions, limitations and screenshots are in
`docs/part2-verification.md`.

## Part 4.3 work in progress — December 3, 2026

Added persistent AI/SMA paper execution, backend-only `.env` settings, account
context for decisions/chat, and WebRTC voice controls. Four new backend tests and
the mock-provider browser checks passed. Real OpenAI connectivity, Agents SDK
chart assessment and paper decision/checked skip passed. A real model incorrectly
claimed a crossover; the deterministic execution gate rejected it. Voice SDP
negotiation and real two-way audio transport succeeded with a synthetic microphone;
the voice response correctly stated $1,000 cash and zero shares. All 23 backend
tests passed. Human speech/listening and final submission artifacts remain.
See `docs/part3-verification.md` for observed results and explicit limitations.

Real SDK chat passed the rule-tool and $1,000/zero-share grounding check. The
student confirmed hearing voice replies, but reported Spanish. Voice now defaults
explicitly to English; its request-binding/language test passed and the backend
was restarted. Existing voice sessions must disconnect and reconnect.

## SDK setup recheck — December 3, 2026

Confirmed the running backend interpreter (PID 8020), Python 3.12.14 and existing .deps package directory. openai 3.52.0 and openai-agents 0.24.0 already match requirements.txt, so installation was skipped. AsyncOpenAI, Agent, Runner and function_tool imports succeeded. Both pip check runs returned No broken requirements found (exit 0). No unresolved conflicts, dependency changes or restart required. Exact commands and compatibility evidence are recorded in docs/agent-setup.md.

## Read-only agent tool recheck — December 3, 2026

Reused the existing Market chart reviewer, rule lookup and Decision function. Four targeted Python tests passed, and tests/review.cjs passed against the isolated no-key backend for browser PNG/candle binding and the actual missing-key error. Inspected registered strict schemas and the earlier successful real-provider result: both tools returned the same snapshot ID. No dependency change, new chat interface, new real provider call or restart was required. Details and tool descriptions are in docs/readonly-agent-verification.md.

## Chat panel and current-chart binding — December 3, 2026

Added explicit ambiguous-question clarification instructions and synchronized the current chart card, probability and PNG preview from the same successful tool result. Four targeted Python tests, JavaScript syntax, controlled browser failure/stale-ticker/stale-snapshot checks, and real-agent rule/ambiguous/assessment checks passed. Real AAPL assessment returned WAIT probability 0.4, matching the chat and chart display. No trading actions or dependency changes. Detailed results and the observed narrative limitation are in docs/chat-panel-verification.md.

## Conversation comparison recheck — December 3, 2026

Reused persistent same-ticker/mode comparison and cleared the chart card on New chat. Five targeted Python tests and the three-question UI test, refresh restoration, backend restart and New chat isolation passed with the explicit mock provider. Real recorded AAPL comparisons returned WAIT/0.5 at 22:31 UTC and SELL/0.7 at 22:33 UTC; previous result, tool output, both chart times and the current card matched. Saved screenshots and test harness limitations are recorded in docs/chat-verification.md. No dependency change or trading action.

## Scanner/Decision defaults recheck — December 3, 2026

Existing agents match the approved complete/non-stale rising-close condition, percentage-increase/ticker ranking, limit 3 and rules-before-assessment order. Both targeted Python tests passed, including new duplicate/out-of-scan/ranking/tampered-image checks. Running-interface selected WAIT (0.8) and empty-list scenarios passed with explicit synthetic evidence and a mocked provider; screenshots refreshed. No new real scanner provider call, dependency change or trading action. Details: docs/scanner-agent-verification.md.

## Run once/Start/Stop session recheck — December 3, 2026

Verified existing 60-second/5-cycle/20-call defaults including Decision API admissions. All four session unit tests passed, including the added Stop-during-interval check. Running-interface checks passed for one cycle, two serialized cycles, exact four-call quota, duplicate delivery suppression, slow Stop/late results, and scanner evidence/tool result log binding. One completed assessment per candidate/cycle was preserved. Tests use explicit synthetic evidence and a mocked provider; no live scanner session or package change. Results/screenshots: docs/session-verification.md.

## Part 3 report draft

Wrote report.md in plain first person using observed results, with real-provider and mocked checks distinguished. Preserved the Part 2 report in docs/report-part2.md. Clean-checkout verification, English voice reconfirmation, recordings and final published commit/evidence links remain explicitly pending. No commit or publication was performed for this writing request.

## Student recording review — December 3, 2026

Reviewed Screen Recording 2026-12-03 191458.mp4 through sampled frames and timestamped audio transcription, including the ending. Sample mode and 1-minute candles are visible. The paper cycle reports that the completed bar was already processed (no fresh model call), and the saved BUY/SMA-none/skipped result and unchanged account are displayed and explained. The recording includes the WAIT rule question and a real English voice exchange correctly reporting 1,000 dollars cash/equity, zero shares and no gains. Voice language reconfirmation is complete. The full file is 141.44 seconds; the student asked to retain the full recording despite the assignment's shorter target. No video was edited or published. Updated report facts; process screencast and publication remain pending.

## Part 3 release preparation

Published source 4a10337e82f28564322f13083072fa9fd200bc26 and the student's full latest demo. Separate clean checkout passed all 24 Python tests and both chart/backtest and read-only review browser checks, with no key or prior database; its tracked files remain unchanged. Demo download returned HTTP 200. Updated report with exact source/video/evidence links. Student explicitly declined a separate process screencast. GitHub workflow is being checked before handoff. Details: docs/part3-release.md.

Part 3 source GitHub Actions run 47235488812 completed successfully, including all Python and browser workflow steps. Final report and release notes now record the green source checks and published demo. No separate process screencast is included per the student's instruction.

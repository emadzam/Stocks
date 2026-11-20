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

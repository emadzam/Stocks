# AAPL Market Dashboard

A local workstation for viewing Yahoo Finance observations as one-minute AAPL
candles and volume. Use Live for the Yahoo feed and Replay to review observations
already recorded in SQLite.

## Start locally

Install Python 3.12 and Node.js with npm. From the project root, run:

```powershell
python -m pip install -r requirements.txt
npm install
python -m uvicorn app:app
```

Open http://127.0.0.1:8000. Startup initializes `data/market.sqlite3` automatically.
Use **Check connection** for the FastAPI health round trip. The default **Sample**
view draws the three supplied synthetic candles from `/api/history`. Select a
candle on the chart or from **Inspect candle** to see its OHLC and volume.
Select **Live** for Yahoo Finance and **Replay** for stored observations.
In Replay, leave both dates blank for the latest recordings, or enter a UTC
time range and select **Play range**. The start is inclusive and the end is exclusive.
FastAPI serves the Vue assets and the API from the same localhost origin.
Press Ctrl+C in the server terminal to stop it.
Set `MARKET_OFFLINE=1` in the server environment to exercise replay with the feed
disabled. Set `MARKET_DB` to use a separate test database. No credentials are needed.

Run `python -m unittest -v` for the SQLite and candle checks, and run
`python probe.py` during regular market hours to check the Yahoo subscription.
The supplied `prompts/` folder contains the course walkthrough and sample data.

## Project layout

- `backend/` contains the FastAPI routes, Yahoo subscription, and SQLite logic.
- `frontend/` contains the Vue dashboard and Lightweight Charts integration.
- `docs/` contains the data flow and verification record.

## Part 4.2 strategy panel

Under the market chart, choose recorded AAPL history or the clearly labeled
synthetic strategy sample. Choose short and long SMA windows and starting cash,
then select **Run backtest**. The chart draws the two averages and crossover
markers. The account summary, orders/fills table, and expandable history show
the simulated outcomes. Runs are saved in SQLite and retrievable through
`GET /api/backtests/{id}`. Every run starts an independent account.
The **Recorded AAPL demo** option uses the bundled fixed historical sample in
`backend/data/recorded-aapl-demo.json` so the demonstrated run can be reproduced
without waiting for live market observations.

Run `python -m unittest -v` for market and strategy verification.
`node tests/part2.cjs` runs the strategy browser check with the same environment
and local server described in `docs/verification.md`. GitHub Actions runs both
browser scripts and the Python checks on pushes and pull requests.

## Read-only chart reviewer

## Part 4.3 local configuration and paper bot

Save `OPENAI_API_KEY=your-new-key` in the ignored root `.env` file. Backend startup
loads only the OpenAI key/model settings; existing process settings take priority.
Never commit this file. Restart the backend after changing it. No new dependency
is required. The existing Python 3.12 environment and pinned SDK versions are reused.

**AI-assisted simulated trading** uses the market chart above it. **Start paper bot**
runs at most five sequential cycles, 60 seconds after each settles. Each new
completed bar makes one Decision API request with no automatic retries; repeated
bars make none. **Stop paper bot** prevents later cycles and invalidates in-flight
decisions. A previously queued order stays saved for a later cycle.

The backend combines completed SMA crossovers with validated model decisions:
BUY requires an upward crossover and no position; SELL requires a downward
crossover and shares. HOLD, WAIT, disagreement and invalid responses submit no
new order. A queued order fills at the next available completed bar's open.
This uses whole shares, zero fees/slippage and no real broker. Its independent
$1,000 paper account, fills and decision activity persist in SQLite `paper_bot`.
The account binds to its first data mode, interval and SMA windows. Refresh
stops automatic cycles but retains the account. Backend restarts retain it too.

**Live voice assistant** negotiates WebRTC through `/api/voice`. The API key
stays on the backend; the browser sends/receives audio directly with OpenAI.
The voice model receives numerical chart data, rules and account state frozen
at connection time; the vision decision separately receives the actual chart PNG.
Voice cannot execute trades. Disconnect stops microphone tracks and closes the
peer connection. Connection timeout, microphone denial and provider failures are
shown visibly. Sessions end after five minutes. Reconnect for fresh context.

`python -m unittest -v` includes deterministic Part 3 tests. `node tests/part3.cjs`
uses `python -m tests.part3_server` on port 18778 with a mocked provider. The
`live_part3.cjs` and `live_voice.cjs` scripts require `RUN_LIVE_PART3=1`, make real
paid calls, and are excluded from CI. The latter uses a synthetic microphone,
so it does not substitute for a human speech/listening check.

### Existing read-only reviewer

The backend pins `openai==3.52.0` and `openai-agents==0.24.0`.
The Agents SDK requires websockets below 17, so this project uses 16.1.1.
Set a newly created `OPENAI_API_KEY` in the backend process environment and
restart the backend. Keep the key on the server. The reviewer uses
`OPENAI_AGENT_MODEL` and `OPENAI_DECISION_MODEL` if set, defaulting to
`gpt-4.1-mini`. A review can make multiple model calls and incur API charges.

**Capture and assess chart** sends the current market chart PNG, capture time,
source, duration, SMA windows, and displayed candles together to
`POST /api/chart-review`. Image text is treated as untrusted data. The agent
registers only `read_workstation_rules` and `request_chart_assessment`.
It can explain rules and request an advisory decision. Results include the
actual tool outputs and errors, associated with a SHA-256 snapshot identifier.
Repeated assessment tool calls within one review reuse the same decision.

`GET /api/rules` and `POST /api/decision` expose the same underlying functions
as the agent tools. Snapshot binding identifies the client-supplied image/data
pair; it does not independently verify the image against Yahoo. Each review is
request-scoped and does not write to the market database or simulated account.
The assessment button is a connection check and review control. Chart chat
provides a conversation with the same tools and a fresh capture per message.

## Conversation history

Chart chat captures a fresh chart image and displayed candles for each message.
**New chat** creates a new UUID conversation. The active ID is stored in this
browser's local storage as `stocks.conversation`. Messages, candle metadata,
chart times and actual tool results are stored in `conversations` and
`chat_turns` in the existing SQLite market database. PNG images are processed
for the current request and are not saved in history.
New chat also clears the prior conversation's visible assessment and PNG preview.
Refreshing restores saved turns but does not reattach an old image or decision
to the default chart. A fresh assessment updates the current-chart card.

The next message includes the conversation ID. The backend loads its history,
finds the latest successful chart assessment for the same symbol and data mode,
and supplies that tool result and chart time to the agent. Failed assessments
and other modes are excluded from the comparison. The last 20 conversation
turns are supplied as context, alongside the latest matching assessment.

Refreshing reloads the conversation ID from local storage and fetches its turns
from SQLite. The chart view itself returns to its default Sample mode. A backend
restart preserves completed history when the same database is used; interrupted
requests are marked as interrupted. Clearing browser storage, switching browsers,
or using New chat starts separate history. Existing conversations remain stored
and can still be retrieved by their ID. A missing database or ID creates a new chat.

Comparison cards display choices, probabilities and both chart times directly
from tool results. Missing probabilities are labeled unavailable. Probabilities
are model estimates and are not calibrated forecasts of trading profit.

## Recorded cutoff scans

Use **Recorded cutoff scan** to choose four or five tickers and a UTC minute
boundary. The initial ticker list is AAPL, MSFT, NVDA, AMZN and GOOGL.
The default cutoff is the last whole-minute boundary at or before the latest
recorded receipt. The scan freezes exactly the two minute intervals immediately
before it, using only observations whose source time is before the cutoff and
whose receipt time is at or before it. Later corrections are excluded.

Missing intervals remain empty. Stale means the most recent available source
observation is more than 60 seconds old at the cutoff. A ticker with no available
recording is labeled missing. These are recorded evidence ages relative to the
cutoff. Quote coverage may be partial even when a minute interval has ended.

Each capture gets a UUID, evidence hash, saved PNG and image hash. SQLite retains
the immutable evidence and image; portable JSON and PNG files are exported under
`data/scans/<scan-id>/`. The UI shows the saved bar times and values and can
reload the last scan after refresh or backend restart. **Open saved manifest**
retrieves the scan by ID. An interrupted image save can be resumed with
**Finish saving images**. Existing image bytes cannot be replaced.

The scan reuses the installed chart library and shared Python candle aggregation.
It does not require a model call. Synthetic fixtures use a separate database and
are labeled in their manifests and chart images. The scanner reads all stored
symbols, while the existing live feed subscribes only to AAPL. Other tickers
remain missing until recordings for them exist.

## Scanner and Decision Agents

On a saved cutoff scan, select **Run once** or **Start**. The Scanner
Agent calls `read_saved_watchlist`, which reads only that scan's saved evidence.
The approved selection rule requires both one-minute bars to be present and
complete, non-stale evidence, and a rising close. Candidates are ranked by
percentage close increase descending, with equal increases ranked by ticker
alphabetically. The initial limit is 3 and can be set from 1 to 5. An empty list
is a valid outcome.

The backend checks every candidate's ticker, capture ID, eligibility, ranking
and limit. It then retrieves the original saved PNG and bars, checks their
hashes, and binds them to a separate Decision Agent context. That agent reuses
`read_workstation_rules` followed by `request_chart_assessment`. Tool enablement
and backend validation enforce this order. Both agents use the installed SDK.

Completed tool results are saved to SQLite and polled by the UI. Each selected
capture displays its own chart time, returned choice, probability when available,
explanation and tool results beside its image. Selection does not imply BUY.
WAIT can be returned for a selected chart, and no account order is submitted.
New decisions support buy/sell/hold/wait probabilities. Legacy three-choice
records remain readable, and missing probabilities remain unavailable.

Run progress is stored in `scan_agent_runs`. Refresh restores the last run for
the displayed scan. Backend restarts mark unfinished runs interrupted while
retaining completed tool results. Provider errors appear as errors rather than
as empty candidate lists.

## Run once, Start and Stop

The approved defaults are 60 seconds between settled cycles, 5 maximum cycles
and 20 admitted model requests per session. **Run once** uses one cycle.
**Start** runs cycles sequentially with the configured interval. Each cycle uses
the selected immutable saved scan. No second session or cycle starts while the
current session still has in-flight work.

The call counter wraps every SDK model request and every Decision API request.
It counts admitted attempts, including failed attempts, and disables automatic
HTTP retries. Local rule/observation lookups consume no model-request slot.
The limit is enforced before dispatch, including each additional model turn.
Actual requests per cycle depend on model behavior. Manual chat requests
outside this session are separate.

**Stop** immediately prevents new requests and cycles and wakes an interval wait.
It allows an already dispatched request to settle. A response arriving afterward
is logged as late and cannot replace a completed assessment. The interface shows
stopping until in-flight work settles. A fatal cycle error ends the session.
Existing 90-second agent-run timeouts still bound individual agent runs.

The read-only activity log preserves scanner evidence, corresponding chart tool
results, model-call admissions, late responses, failures and duplicate deliveries.
Filter it by category and match results by cycle and capture ID.
SQLite enforces one completed assessment per session/cycle/capture. Repeated
delivery is logged without a second completed assessment. A final allowed
Decision API response can complete an assessment even when quota exhaustion
prevents a later narration request.

Session state, activity, delivery identities and completed assessments are
stored in SQLite. Refresh resumes polling using the browser's saved session ID.
Backend restart preserves the log and marks unfinished sessions interrupted.

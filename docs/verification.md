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

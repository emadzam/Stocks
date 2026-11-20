# Recorded cutoff scan

The chart assessment tool was inspected. Its request-scoped chart context and
Decision API remain read-only. The symbol schema and model instructions now
accept the bound ticker instead of hardcoding AAPL. The scanner prepares saved
evidence and does not call the model. No new dependency was needed.

The initial list was chosen as AAPL, MSFT, NVDA, AMZN and GOOGL because the
request did not specify symbols. The UI accepts any four or five unique ticker
names. A stale threshold of 60 seconds relative to the cutoff was selected.
This threshold and the recorded cutoff are visible in the saved evidence.

## Actual recorded scan

Scan ID `365185ba-f9ea-4e78-808b-230addba1596` uses one cutoff,
**2026-11-19T23:45:00Z**. Its two requested minute starts are
**23:43:00Z** and **23:44:00Z**.

| Ticker | Capture ID | Evidence |
| --- | --- | --- |
| AAPL | 46d2e404-2c1f-4041-a475-83ab5da02f16 | Both bars present, closes $350.75 and $351.10; recent observation at cutoff |
| MSFT | 72f297d8-5944-47f8-83ce-947cd46f2b6f | Both minutes missing |
| NVDA | 772ff5cf-a49a-4135-bfb3-994712bf6dec | Both minutes missing |
| AMZN | 573f2dbf-47cb-4060-8ccd-0a665c29eb5d | Both minutes missing |
| GOOGL | b4e9067b-6c41-43d3-9e3a-6d3197c9c487 | Both minutes missing |

The existing live subscription records only AAPL. The other four captures
contain blank charts with explicit missing-evidence labels. Their prices were
left unknown. Each ticker has a saved PNG and JSON file in
`data/scans/365185ba-f9ea-4e78-808b-230addba1596/`, alongside `scan.json`.
The same manifest and images are stored in SQLite and retrievable by their IDs.

The actual-recording browser check passed. It advanced Replay, retrieved the
same scan again, and compared all five manifests and PNGs byte-for-byte.
It also checked rejection of image replacement and restoration after refresh.
No capture changed.

## Cutoff rules and checks

The scan uses the raw observation store instead of the currently displayed
replay. Only records with source time before the cutoff and receipt time at or
before it participate. For each source timestamp, the latest revision available
by the cutoff is selected. OHLC and volume use the same aggregation helper as
the existing market candles. The two requested intervals are never substituted
with older available intervals.

Fourteen Python tests passed, including the original market, strategy and agent
checks. The scan test verifies an after-cutoff correction is excluded, confirms
the two exact minute starts, exercises missing and stale evidence, and checks
the original saved manifest and PNG after replay advances. Database triggers
prevent changes to saved evidence and replacement of a saved image.

The synthetic browser run saved five images, verified the displayed timestamps,
advanced Replay to the later $105 candle, then compared the saved manifest and
every PNG byte-for-byte. Nothing changed. It also verified that image replacement
returns HTTP 409 and that refresh restores the saved scan.

## Synthetic fixture

The separate test database `data/scan-test.sqlite3` is explicitly labeled
**SYNTHETIC TEST DATA**. Its cutoff is 2026-11-12T17:02:00Z.
AAPL's 17:00 and 17:01 bars close at $100 and $101 with volumes 4 and 6.
A $999 correction arrives after the cutoff and is excluded. MSFT is stale
with one missing minute, NVDA is stale with both target minutes missing,
AMZN has both bars, and GOOGL has no recordings.

- [Synthetic scan screenshot](evidence/scan-synthetic.png)
- [Actual recorded AAPL capture screenshot](evidence/scan-recorded.png)

## Repeat

Start the normal backend and use the scanner in the dashboard, or post an ID,
ticker list and timezone-aware minute cutoff to `/api/scans`. Reusing a scan ID
with the same settings retrieves the existing frozen capture. The image save
route accepts the browser-rendered PNG once. The API and JSON manifest expose
the capture IDs and image/evidence hashes.

For the synthetic browser check, run `python -m tests.scan_fixture`, start the
backend on port 18772 with `MARKET_DB=data/scan-test.sqlite3`,
`MARKET_OFFLINE=1`, `MARKET_SYNTHETIC=1` and an explicit synthetic dataset label,
then run `node tests/scan.cjs` with the existing Playwright/browser configuration.
The GitHub Actions workflow includes this check.

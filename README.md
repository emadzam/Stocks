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

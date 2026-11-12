import asyncio
import csv
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from yfinance import AsyncWebSocket

from .market import Market, SYMBOL

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
logger = logging.getLogger("uvicorn.error")


async def ingest(app):
    market = app.state.market
    while True:
        arrived = asyncio.Event()

        def receive(message):
            if market.record(message):
                app.state.status = "Receiving updates"
                arrived.set()

        app.state.status = "Connecting"
        try:
            async with AsyncWebSocket(verbose=False) as feed:
                await feed.subscribe(SYMBOL)
                app.state.status = "Waiting for updates"
                listener = asyncio.create_task(feed.listen(receive))
                try:
                    while True:
                        await asyncio.wait_for(arrived.wait(), timeout=60)
                        arrived.clear()
                finally:
                    listener.cancel()
                    await asyncio.gather(listener, return_exceptions=True)
        except Exception as exc:
            logger.warning("Yahoo Finance feed unavailable: %s", exc)
            app.state.status = "Feed unavailable"
            await asyncio.sleep(10)


@asynccontextmanager
async def lifespan(app):
    app.state.market = Market(os.environ.get("MARKET_DB", str(ROOT / "data/market.sqlite3")))
    app.state.status = "Feed unavailable"
    task = None if os.environ.get("MARKET_OFFLINE") == "1" else asyncio.create_task(ingest(app))
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        app.state.market.db.close()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/history")
def history():
    path = ROOT / "prompts/data/sample-candles.csv"
    with path.open(newline="", encoding="utf-8") as sample:
        rows = [{
            "timestamp": row["timestamp"],
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": int(row["volume"]),
        } for row in csv.DictReader(sample)]
    return sorted(rows, key=lambda row: row["timestamp"])


@app.get("/vendor/{name}")
def vendor(name: str):
    files = {
        "vue.js": "vue/dist/vue.global.prod.js",
        "charts.js": "lightweight-charts/dist/lightweight-charts.standalone.production.js",
    }
    if name not in files:
        raise HTTPException(404)
    path = ROOT / "node_modules" / files[name]
    if not path.is_file():
        raise HTTPException(503, "Run npm install in the project folder.")
    return FileResponse(path, media_type="text/javascript")


def snapshot(market, status, replay_ms=None):
    now = time.time_ns() // 1_000_000
    return {
        "status": status,
        "source_ms": market.latest,
        "received_ms": market.last_received,
        "replay_ms": replay_ms,
        "server_ms": now,
        "candles": [{**candle, "volume": None} for candle in market.candles()],
    }


@app.websocket("/ws/live")
async def live(ws: WebSocket):
    await ws.accept()
    market = app.state.market
    try:
        while True:
            market.complete_due()
            await ws.send_json(snapshot(market, app.state.status))
            await asyncio.sleep(1)
    except (WebSocketDisconnect, OSError):
        pass


@app.websocket("/ws/replay")
async def replay(ws: WebSocket, start_ms: int | None = None, end_ms: int | None = None):
    await ws.accept()
    if start_ms is not None and end_ms is not None and start_ms >= end_ms:
        await ws.send_json(snapshot(app.state.market, "Invalid replay range"))
        await ws.close()
        return
    recorded = app.state.market.replay(start_ms, end_ms)
    market = Market(":memory:")
    replay_ms = None
    try:
        await ws.send_json(snapshot(market, "Replaying recordings"))
        for message, received in recorded:
            market.record(message, received)
            market.complete_due(received)
            replay_ms = int(message["time"])
            await ws.send_json(snapshot(market, "Replaying recordings", replay_ms))
            await asyncio.sleep(0.08)
        status = "Replay finished" if recorded else "No recordings yet"
        await ws.send_json(snapshot(market, status, replay_ms))
        await ws.close()
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        market.db.close()

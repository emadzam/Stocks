import asyncio
import csv
import logging
import os
import time
import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from yfinance import AsyncWebSocket
from fastapi import Query
from pydantic import BaseModel, Field

from .market import Market, SYMBOL
from .strategy import as_of_close_history, backtest, indicators
from .chart_review import ChartSnapshot, assess_chart, lookup_rules
from .review_agent import ReviewContext, error_result, review_snapshot
from .conversations import Conversations
from .scans import CaptureImage, ScanRequest, ScanStore
from .scan_agents import AgentRuns, ScanOptions
from .cycle_sessions import CycleSessions, SessionOptions
from .paper_bot import PaperBot
from .voice import VoiceOffer, create_voice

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
    app.state.market.db.execute("""
        CREATE TABLE IF NOT EXISTS strategy_runs (
            id TEXT PRIMARY KEY, created_ms INTEGER NOT NULL, request TEXT NOT NULL,
            result TEXT NOT NULL
        )
    """)
    app.state.market.db.commit()
    app.state.conversations = Conversations(app.state.market.db)
    app.state.scans = ScanStore(
        app.state.market.db, ROOT / "data/scans",
        label=os.environ.get("MARKET_DATA_LABEL", "Recorded Yahoo Finance observations"),
        synthetic=os.environ.get("MARKET_SYNTHETIC") == "1",
    )
    app.state.agent_runs = AgentRuns(app.state.market.db, app.state.scans)
    app.state.cycle_sessions = CycleSessions(app.state.market.db, app.state.agent_runs)
    app.state.paper_bot = PaperBot(app.state.market.db)
    task = None if os.environ.get("MARKET_OFFLINE") == "1" else asyncio.create_task(ingest(app))
    try:
        yield
    finally:
        await app.state.cycle_sessions.close()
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


@app.get('/api/paper-account')
async def paper_account():
    return app.state.paper_bot.state


@app.post('/api/paper-cycle')
async def paper_cycle(request: ChartSnapshot):
    try:
        return await app.state.paper_bot.cycle(request)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post('/api/paper-stop')
async def paper_stop():
    app.state.paper_bot.epoch += 1
    return {'ok': True, 'message': 'No new cycle or order; an existing pending order remains saved.'}


@app.post('/api/voice')
async def voice(request: VoiceOffer):
    try:
        account = {k: app.state.paper_bot.state[k] for k in
                   ('cash', 'shares', 'equity', 'realized', 'unrealized', 'source', 'last_time')}
        return Response(await create_voice(request, account), media_type='application/sdp')
    except Exception as exc:
        return Response(json.dumps({'error': error_result(exc)}), status_code=502, media_type='application/json')


@app.get("/api/scans/defaults")
async def scan_defaults():
    return app.state.scans.defaults()


@app.post("/api/scans")
async def create_scan(request: ScanRequest):
    try:
        return app.state.scans.create(request)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/scans/{scan_id}")
async def get_scan(scan_id: uuid.UUID):
    try:
        return app.state.scans.get_scan(str(scan_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/scans/{scan_id}/agent-runs")
async def start_scan_agents(scan_id: uuid.UUID, options: ScanOptions):
    try:
        session = app.state.cycle_sessions.create(
            str(scan_id), SessionOptions(candidate_limit=options.limit), once=True)
        result = app.state.agent_runs.get(session["run_ids"][0])
        result["session_id"] = session["id"]
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return result


@app.post("/api/scans/{scan_id}/sessions")
async def start_cycle_session(scan_id: uuid.UUID, options: SessionOptions, once: bool = False):
    try:
        return app.state.cycle_sessions.create(str(scan_id), options, once=once)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/sessions/{session_id}")
async def session_state(session_id: uuid.UUID):
    try:
        return app.state.cycle_sessions.get(str(session_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/sessions/{session_id}/stop")
async def stop_session(session_id: uuid.UUID):
    try:
        return app.state.cycle_sessions.stop(str(session_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/sessions/{session_id}/activity")
async def session_activity(session_id: uuid.UUID):
    try:
        return app.state.cycle_sessions.activity(str(session_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/agent-runs/{run_id}")
async def get_agent_run(run_id: uuid.UUID):
    try:
        return app.state.agent_runs.get(str(run_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/captures/{capture_id}")
async def get_capture(capture_id: uuid.UUID):
    try:
        return app.state.scans.get_capture(str(capture_id))
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.put("/api/captures/{capture_id}/image")
async def save_capture_image(capture_id: uuid.UUID, request: CaptureImage):
    try:
        return app.state.scans.save_image(str(capture_id), request.image)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/captures/{capture_id}/image")
async def capture_image(capture_id: uuid.UUID):
    try:
        return Response(app.state.scans.image(str(capture_id)), media_type="image/png",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/rules")
def rules(topic: str = "all"):
    if topic not in {"all", "sma", "execution", "data", "assessment"}:
        raise HTTPException(422, "Unknown rule topic.")
    return lookup_rules(topic)


@app.post("/api/decision")
async def decision(request: ChartSnapshot):
    snapshot_id = ReviewContext(request).snapshot_id
    try:
        state = app.state.paper_bot.state
        account = {k: state[k] for k in ('cash', 'shares', 'equity', 'realized', 'unrealized', 'source', 'last_time')}
        return {"ok": True, "snapshot_id": snapshot_id, "decision": await assess_chart(request, account=account)}
    except Exception as exc:
        return {"ok": False, "snapshot_id": snapshot_id, "error": error_result(exc)}


@app.post("/api/chart-review")
async def chart_review(request: ChartSnapshot):
    return await review_snapshot(request)


class ChatRequest(BaseModel):
    request_id: uuid.UUID
    question: str = Field(min_length=1, max_length=4000)
    snapshot: ChartSnapshot


@app.post("/api/conversations")
async def new_conversation():
    return {"id": app.state.conversations.create()}


@app.get("/api/conversations/{conversation_id}")
async def conversation_history(conversation_id: uuid.UUID):
    store = app.state.conversations
    if not store.exists(str(conversation_id)):
        raise HTTPException(404, "Conversation not found")
    return {"id": str(conversation_id), "turns": store.turns(str(conversation_id))}


@app.post("/api/conversations/{conversation_id}/messages")
async def chat_message(conversation_id: uuid.UUID, request: ChatRequest):
    store = app.state.conversations
    conversation_id = str(conversation_id)
    if not store.exists(conversation_id):
        raise HTTPException(404, "Conversation not found")
    history = store.turns(conversation_id)
    try:
        existing = store.reserve(conversation_id, str(request.request_id),
                                 request.question, request.snapshot)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if existing is None:
        raise HTTPException(409, "This request is still in progress.")
    if existing is not False:
        return existing
    state = app.state.paper_bot.state
    account = {k: state[k] for k in ('cash', 'shares', 'equity', 'realized', 'unrealized',
                                   'source', 'minutes', 'last_time', 'pending')}
    account['recent_activity'] = state['activity'][-5:]
    result = await review_snapshot(request.snapshot, question=request.question, history=history, account=account)
    store.finish(str(request.request_id), result)
    return result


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


class StrategyRequest(BaseModel):
    short: int = Field(default=2, ge=1, le=499, strict=True)
    long: int = Field(default=3, ge=2, le=500, strict=True)
    initial_cash: float = Field(default=1000, gt=0, le=100000000, allow_inf_nan=False)
    source: str = "recorded"


def strategy_candles(source):
    if source == "recorded_demo":
        path = ROOT / "backend/data/recorded-aapl-demo.json"
        return json.loads(path.read_text(encoding="utf-8"))["candles"]
    if source == "recorded":
        return as_of_close_history(app.state.market.candles(), app.state.scans.freeze_ticker)
    if source == "sample":
        # Published course hand calculation extended to include a next-bar fill.
        closes = [13, 10, 7, 13, 19, 7, 1, 10, 16, 20, 8, 4, 12, 18, 9, 5]
        return [{"time": 1794234600 + index * 60,
                 "open": closes[index - 1] if index else close,
                 "high": max(closes[index - 1] if index else close, close),
                 "low": min(closes[index - 1] if index else close, close),
                 "close": close, "volume": None, "complete": True}
                for index, close in enumerate(closes)]
    raise HTTPException(422, "Choose recorded, recorded_demo, or sample.")


@app.get("/api/indicators")
async def sma(short: int = Query(2, ge=1, le=499), long: int = Query(3, ge=2, le=500),
        source: str = "recorded"):
    try:
        return indicators(strategy_candles(source), short, long)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/backtest")
async def run_strategy(request: StrategyRequest):
    candles = strategy_candles(request.source)
    if len(candles) < request.long + 1:
        raise HTTPException(422, "Need at least long window + 1 completed candles. Try the synthetic strategy sample.")
    try:
        result = backtest(candles, request.short, request.long, request.initial_cash)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    run_id = str(uuid.uuid4())
    result.update(id=run_id, source=request.source, candles=candles, short=request.short,
                  long=request.long, initial_cash=request.initial_cash)
    with app.state.market.db:
        app.state.market.db.execute("INSERT INTO strategy_runs VALUES (?, ?, ?, ?)",
                                   (run_id, time.time_ns() // 1000000,
                                    request.model_dump_json(), json.dumps(result)))
    return result


@app.get("/api/backtests/{run_id}")
async def saved_strategy(run_id: str):
    row = app.state.market.db.execute("SELECT result FROM strategy_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Run not found")
    return json.loads(row[0])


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

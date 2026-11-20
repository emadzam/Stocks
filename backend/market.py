import json
import sqlite3
import time
from pathlib import Path

SYMBOL = "AAPL"
INTERVAL = 60_000


class Market:
    def __init__(self, path):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY,
                symbol TEXT NOT NULL,
                source_ms INTEGER NOT NULL,
                received_ms INTEGER NOT NULL,
                revision INTEGER NOT NULL,
                price REAL NOT NULL,
                size INTEGER,
                payload TEXT NOT NULL,
                UNIQUE(symbol, source_ms, revision),
                UNIQUE(symbol, source_ms, payload)
            );
            CREATE TABLE IF NOT EXISTS candles (
                symbol TEXT NOT NULL,
                start_ms INTEGER NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume INTEGER,
                complete INTEGER NOT NULL,
                PRIMARY KEY(symbol, start_ms)
            );
        """)
        self.latest = self.db.execute(
            "SELECT MAX(source_ms) FROM observations WHERE symbol = ?", (SYMBOL,)
        ).fetchone()[0]
        latest_receipt = self.db.execute(
            "SELECT received_ms FROM observations WHERE symbol = ? ORDER BY id DESC LIMIT 1",
            (SYMBOL,),
        ).fetchone()
        self.last_received = latest_receipt[0] if latest_receipt else None
        self.complete_due()

    def complete_due(self, now=None):
        now = now if now is not None else time.time_ns() // 1_000_000
        with self.db:
            return self.db.execute(
                "UPDATE candles SET complete = 1 WHERE complete = 0 AND start_ms + ? <= ?",
                (INTERVAL, now),
            ).rowcount > 0

    def record(self, message, received_ms=None):
        received_ms = received_ms if received_ms is not None else time.time_ns() // 1_000_000
        if message.get("id") != SYMBOL:
            return False
        try:
            source = int(message["time"])
            price = float(message["price"])
            if source <= 0 or not 0 < price < float("inf"):
                return False
        except (KeyError, TypeError, ValueError, OverflowError):
            return False
        try:
            size = int(message["last_size"])
            size = size if size > 0 else None
        except (KeyError, TypeError, ValueError, OverflowError):
            size = None
        payload = json.dumps(message, sort_keys=True)
        start = source - source % INTERVAL
        with self.db:
            inserted = self.db.execute("""
                INSERT INTO observations
                SELECT NULL, ?, ?, ?, COALESCE(MAX(revision), 0) + 1, ?, ?, ?
                FROM observations WHERE symbol = ? AND source_ms = ?
                ON CONFLICT(symbol, source_ms, payload) DO NOTHING
            """, (SYMBOL, source, received_ms, price, size, payload, SYMBOL, source))
            if not inserted.rowcount:
                return False
            self.rebuild_candle(start, received_ms)
            self.rebuild_candle(start + INTERVAL, received_ms)
        self.latest = max(self.latest or source, source)
        self.last_received = received_ms
        return True

    def rebuild_candle(self, start, received_ms):
        rows = self.db.execute("""
            SELECT price, size, payload FROM observations
            WHERE symbol = ? AND source_ms >= ? AND source_ms < ?
            GROUP BY source_ms HAVING revision = MAX(revision)
            ORDER BY source_ms
        """, (SYMBOL, start, start + INTERVAL)).fetchall()
        if not rows:
            return
        baseline = self.db.execute("""
            SELECT payload FROM observations
            WHERE symbol = ? AND source_ms >= ? AND source_ms < ?
            ORDER BY source_ms DESC, revision DESC LIMIT 1
        """, (SYMBOL, start - INTERVAL, start)).fetchone()
        values = aggregate_candle(rows, baseline[0] if baseline else None)
        self.db.execute("""
            INSERT INTO candles VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol, start_ms) DO UPDATE SET
                open = excluded.open, high = excluded.high, low = excluded.low,
                close = excluded.close, volume = excluded.volume,
                complete = MAX(candles.complete, excluded.complete)
        """, (SYMBOL, start, values["open"], values["high"], values["low"], values["close"],
              values["volume"], int(start + INTERVAL <= received_ms)))

    def candles(self):
        rows = self.db.execute("""
            SELECT start_ms, open, high, low, close, volume, complete
            FROM candles WHERE symbol = ? ORDER BY start_ms DESC LIMIT 240
        """, (SYMBOL,))
        fields = ("time", "open", "high", "low", "close", "volume", "complete")
        return [dict(zip(fields, (row[0] // 1000, *row[1:-1], bool(row[-1]))))
                for row in reversed(rows.fetchall())]

    def replay(self, start_ms=None, end_ms=None):
        rows = self.db.execute("""
            SELECT payload, received_ms FROM (
                SELECT payload, received_ms, id FROM observations WHERE symbol = ?
                AND (? IS NULL OR source_ms >= ?)
                AND (? IS NULL OR source_ms < ?)
                ORDER BY id DESC LIMIT 1000
            ) ORDER BY id
        """, (SYMBOL, start_ms, start_ms, end_ms, end_ms))
        return [(json.loads(payload), received) for payload, received in rows]


def session_volume(payload):
    try:
        total = int(json.loads(payload)["day_volume"])
        return total if total >= 0 else None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def aggregate_candle(rows, baseline_payload=None):
    """Aggregate source-ordered latest observations using shared volume rules."""
    prices, sizes, payloads = zip(*rows)
    totals = [session_volume(payload) for payload in payloads]
    if any(total is not None for total in totals):
        sequence = [session_volume(baseline_payload) if baseline_payload else None, *totals]
        if None in sequence or any(a > b for a, b in zip(sequence, sequence[1:])):
            volume = None
        else:
            volume = sequence[-1] - sequence[0]
    else:
        volume = None if None in sizes else sum(sizes)
    return {"open": prices[0], "high": max(prices), "low": min(prices),
            "close": prices[-1], "volume": volume}

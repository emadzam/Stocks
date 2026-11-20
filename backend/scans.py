"""Immutable recorded-cutoff evidence, independent of the advancing replay."""
import base64
import hashlib
import json
import uuid
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from .chart_review import validate_png
from .market import INTERVAL, aggregate_candle

DEFAULT_TICKERS = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL"]


class ScanRequest(BaseModel):
    id: uuid.UUID
    cutoff: datetime
    tickers: list[str] = Field(min_length=4, max_length=5)

    @field_validator("cutoff")
    @classmethod
    def minute_cutoff(cls, value):
        if value.tzinfo is None or value.second or value.microsecond:
            raise ValueError("Use a timezone-aware cutoff aligned to a whole minute.")
        return value

    @field_validator("tickers")
    @classmethod
    def ticker_names(cls, values):
        import re
        if len(set(values)) != len(values) or any(not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,9}", value) for value in values):
            raise ValueError("Use four or five unique uppercase tickers.")
        return values


class CaptureImage(BaseModel):
    image: str = Field(max_length=3000000)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class ScanStore:
    def __init__(self, db, export_root, label="Recorded Yahoo Finance observations", synthetic=False):
        self.db = db
        self.export_root = Path(export_root)
        self.label = label
        self.synthetic = synthetic
        db.executescript("""
            CREATE TABLE IF NOT EXISTS evidence_scans (
                id TEXT PRIMARY KEY, request TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS evidence_captures (
                id TEXT PRIMARY KEY, scan_id TEXT NOT NULL, manifest TEXT NOT NULL,
                chart_png BLOB, image_sha256 TEXT
            );
            CREATE TRIGGER IF NOT EXISTS immutable_capture_data
            BEFORE UPDATE OF manifest ON evidence_captures
            BEGIN SELECT RAISE(ABORT, 'Capture evidence is immutable'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_capture_image
            BEFORE UPDATE OF chart_png ON evidence_captures
            WHEN OLD.chart_png IS NOT NULL
            BEGIN SELECT RAISE(ABORT, 'Capture image is immutable'); END;
        """)

    def defaults(self):
        latest = self.db.execute("SELECT MAX(received_ms) FROM observations").fetchone()[0]
        cutoff = latest // INTERVAL * INTERVAL if latest else None
        recent = self.db.execute("SELECT id FROM evidence_scans ORDER BY rowid DESC LIMIT 1").fetchone()
        return {"tickers": DEFAULT_TICKERS, "cutoff_ms": cutoff,
                "dataset": self.label, "synthetic": self.synthetic,
                "latest_scan_id": recent[0] if recent else None}

    def create(self, request):
        scan_id = str(request.id)
        request_json = canonical(request.model_dump(mode="json"))
        existing = self.db.execute("SELECT request FROM evidence_scans WHERE id = ?", (scan_id,)).fetchone()
        if existing:
            if existing[0] != request_json:
                raise ValueError("Scan ID belongs to different settings.")
            return self.get_scan(scan_id)
        cutoff = int(request.cutoff.timestamp() * 1000)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT INTO evidence_scans VALUES (?, ?)", (scan_id, request_json))
            for ticker in request.tickers:
                capture_id = str(uuid.uuid4())
                evidence = self.freeze_ticker(ticker, cutoff)
                evidence.update(id=capture_id, scan_id=scan_id, dataset=self.label,
                                synthetic=self.synthetic)
                evidence["evidence_sha256"] = hashlib.sha256(canonical(evidence).encode()).hexdigest()
                self.db.execute("INSERT INTO evidence_captures VALUES (?, ?, ?, NULL, NULL)",
                                (capture_id, scan_id, canonical(evidence)))
        return self.get_scan(scan_id)

    def freeze_ticker(self, ticker, cutoff):
        latest = self.db.execute("""
            SELECT source_ms, received_ms FROM observations
            WHERE symbol = ? AND source_ms < ? AND received_ms <= ?
            ORDER BY source_ms DESC, revision DESC LIMIT 1
        """, (ticker, cutoff, cutoff)).fetchone()
        rows = self.db.execute("""
            SELECT source_ms, price, size, payload, received_ms FROM (
                SELECT *, ROW_NUMBER() OVER (
                    PARTITION BY source_ms ORDER BY revision DESC, id DESC
                ) AS rank FROM observations
                WHERE symbol = ? AND source_ms >= ? AND source_ms < ? AND received_ms <= ?
            ) WHERE rank = 1 ORDER BY source_ms
        """, (ticker, cutoff - 3 * INTERVAL, cutoff, cutoff)).fetchall()
        bars = []
        for start in (cutoff - 2 * INTERVAL, cutoff - INTERVAL):
            selected = [row for row in rows if start <= row[0] < start + INTERVAL]
            baseline = [row for row in rows if start - INTERVAL <= row[0] < start]
            bar = {"time": start // 1000, "missing": not bool(selected),
                   "observation_count": len(selected), "complete": True}
            if selected:
                values = aggregate_candle([(row[1], row[2], row[3]) for row in selected],
                                          baseline[-1][3] if baseline else None)
                bar.update(values)
            else:
                bar.update(open=None, high=None, low=None, close=None, volume=None)
            bars.append(bar)
        age = (cutoff - latest[0]) / 1000 if latest else None
        return {"symbol": ticker, "cutoff_ms": cutoff, "minutes": 1, "bars": bars,
                "latest_source_ms": latest[0] if latest else None,
                "latest_receipt_ms": latest[1] if latest else None,
                "source_age_seconds_at_cutoff": age,
                "stale_at_cutoff": age is not None and age > 60,
                "missing_bar_times": [bar["time"] for bar in bars if bar["missing"]],
                "coverage": "Observed quotes only; complete trade coverage is unverified."}

    def get_capture(self, capture_id):
        row = self.db.execute("SELECT manifest, chart_png, image_sha256 FROM evidence_captures WHERE id = ?",
                              (capture_id,)).fetchone()
        if row is None:
            raise KeyError("Capture not found")
        return {**json.loads(row[0]), "image_ready": row[1] is not None,
                "image_sha256": row[2], "image_url": f"/api/captures/{capture_id}/image"}

    def get_scan(self, scan_id):
        row = self.db.execute("SELECT request FROM evidence_scans WHERE id = ?", (scan_id,)).fetchone()
        if row is None:
            raise KeyError("Scan not found")
        captures = [self.get_capture(row[0]) for row in self.db.execute(
            "SELECT id FROM evidence_captures WHERE scan_id = ? ORDER BY rowid", (scan_id,))]
        return {"id": scan_id, "settings": json.loads(row[0]), "captures": captures}

    def image(self, capture_id):
        row = self.db.execute("SELECT chart_png FROM evidence_captures WHERE id = ?", (capture_id,)).fetchone()
        if row is None or row[0] is None:
            raise KeyError("Capture image not found")
        return bytes(row[0])

    def save_image(self, capture_id, data_url):
        capture = self.get_capture(capture_id)
        if not data_url.startswith("data:image/png;base64,"):
            raise ValueError("Use a PNG chart capture.")
        try:
            content = base64.b64decode(data_url.split(",", 1)[1], validate=True)
            validate_png(content)
        except Exception as exc:
            raise ValueError("Invalid PNG capture.") from exc
        digest = hashlib.sha256(content).hexdigest()
        if capture["image_ready"]:
            if digest != capture["image_sha256"]:
                raise ValueError("A saved capture image cannot be replaced.")
        else:
            with self.db:
                self.db.execute("UPDATE evidence_captures SET chart_png = ?, image_sha256 = ? WHERE id = ?",
                                (content, digest, capture_id))
        capture = self.get_capture(capture_id)
        folder = self.export_root / capture["scan_id"]
        folder.mkdir(parents=True, exist_ok=True)
        # Export canonical database contents. Replay never writes these files.
        (folder / f"{capture['symbol']}-{capture_id}.png").write_bytes(content)
        (folder / f"{capture['symbol']}-{capture_id}.json").write_text(
            json.dumps(capture, indent=2), encoding="utf-8")
        (folder / "scan.json").write_text(json.dumps(self.get_scan(capture["scan_id"]), indent=2), encoding="utf-8")
        return capture

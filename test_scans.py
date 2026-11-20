import base64
import sqlite3
import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.market import Market
from backend.scans import DEFAULT_TICKERS, ScanRequest, ScanStore
from backend.strategy import as_of_close_history
from tests.scan_fixture import CUTOFF_MS, seed_scan_data
from test_review_agent import png_url


class ScanTests(unittest.TestCase):
    def test_cutoff_missing_stale_revision_and_immutability(self):
        with tempfile.TemporaryDirectory() as directory:
            market = Market(":memory:")
            self.addCleanup(market.db.close)
            seed_scan_data(market)
            store = ScanStore(market.db, directory, label="SYNTHETIC TEST DATA", synthetic=True)
            request = ScanRequest(id=uuid.uuid4(), tickers=DEFAULT_TICKERS,
                                  cutoff=datetime.fromtimestamp(CUTOFF_MS / 1000, timezone.utc))
            scan = store.create(request)
            self.assertEqual(len(scan["captures"]), 5)
            captures = {capture["symbol"]: capture for capture in scan["captures"]}
            aapl = captures["AAPL"]
            self.assertEqual([bar["time"] for bar in aapl["bars"]],
                             [(CUTOFF_MS - 120000) // 1000, (CUTOFF_MS - 60000) // 1000])
            self.assertEqual([bar["close"] for bar in aapl["bars"]], [100, 101])
            self.assertEqual([bar["volume"] for bar in aapl["bars"]], [4, 6])
            history = as_of_close_history(
                [{"time": (CUTOFF_MS - 120000) // 1000, "complete": True},
                 {"time": (CUTOFF_MS - 60000) // 1000, "complete": True}],
                store.freeze_ticker)
            self.assertEqual([bar["close"] for bar in history], [100, 101])
            self.assertFalse(aapl["stale_at_cutoff"])
            self.assertTrue(captures["MSFT"]["stale_at_cutoff"])
            self.assertEqual(len(captures["MSFT"]["missing_bar_times"]), 1)
            self.assertEqual(len(captures["NVDA"]["missing_bar_times"]), 2)
            self.assertIsNone(captures["GOOGL"]["latest_source_ms"])
            self.assertTrue(all(capture["synthetic"] for capture in scan["captures"]))
            self.assertEqual(store.create(request), scan)
            frozen = store.save_image(aapl["id"], png_url())
            image = store.image(aapl["id"])
            manifest = (Path(directory) / scan["id"] / f"AAPL-{aapl['id']}.json").read_bytes()
            # Advance the original replay through later receipts and corrections.
            replay = Market(":memory:")
            self.addCleanup(replay.db.close)
            for message, received in market.replay():
                replay.record(message, received)
            self.assertEqual(replay.candles()[-1]["close"], 105)
            self.assertEqual(store.get_capture(aapl["id"]), frozen)
            self.assertEqual(store.image(aapl["id"]), image)
            self.assertEqual((Path(directory) / scan["id"] / f"AAPL-{aapl['id']}.json").read_bytes(), manifest)
            self.assertEqual(store.save_image(aapl["id"], png_url()), frozen)
            with self.assertRaises(sqlite3.IntegrityError):
                market.db.execute("UPDATE evidence_captures SET manifest = '{}' WHERE id = ?", (aapl["id"],))
            market.db.rollback()
            self.assertEqual(store.image(aapl["id"]), base64.b64decode(png_url().split(",")[1]))

    def test_input_and_scan_id_validation(self):
        with self.assertRaises(ValueError):
            ScanRequest(id=uuid.uuid4(), cutoff="2026-11-12T17:02:30Z", tickers=DEFAULT_TICKERS)
        with self.assertRaises(ValueError):
            ScanRequest(id=uuid.uuid4(), cutoff="2026-11-12T17:02:00Z", tickers=["AAPL"] * 4)


if __name__ == "__main__":
    unittest.main()

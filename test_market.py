import tempfile
import unittest
from pathlib import Path

from backend.market import Market


def tick(time, price, size=3):
    return {"id": "AAPL", "time": time, "price": price, "last_size": size}


class MarketTest(unittest.TestCase):
    def test_duplicate_revision_out_of_order_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "market.sqlite3"
            store = Market(path)
            self.assertTrue(store.record(tick(65_000, 105), 66_000))
            self.assertFalse(store.record(tick(65_000, 105), 67_000))
            self.assertTrue(store.record(tick(65_000, 103, 5), 68_000))
            self.assertTrue(store.record(tick(61_000, 101), 69_000))
            self.assertEqual(store.candles(), [{
                "time": 60, "open": 101, "high": 103, "low": 101,
                "close": 103, "volume": 8, "complete": False,
            }])
            self.assertTrue(store.complete_due(120_000))
            store.db.close()

            store = Market(path)
            try:
                self.assertTrue(store.candles()[0]["complete"])
                self.assertEqual(store.latest, 65_000)
                replay = Market(":memory:")
                self.addCleanup(replay.db.close)
                rows = store.replay()
                self.assertEqual([received for _, received in rows], [66_000, 68_000, 69_000])
                self.assertEqual([received for _, received in store.replay(61_000, 65_000)], [69_000])
                self.assertEqual(store.replay(66_000, 67_000), [])
                for message, received in rows:
                    replay.record(message, received)
                replay.complete_due(120_000)
                self.assertEqual(replay.candles(), store.candles())
            finally:
                store.db.close()

    def test_unknown_volume_is_missing(self):
        store = Market(":memory:")
        self.addCleanup(store.db.close)
        store.record(tick(61_000, 101), 62_000)
        store.record({"id": "AAPL", "time": 63_000, "price": 102}, 64_000)
        self.assertIsNone(store.candles()[0]["volume"])

    def test_starter_prompt_cumulative_volume_example(self):
        store = Market(":memory:")
        self.addCleanup(store.db.close)
        start = 1_794_236_400_000
        for offset, price, total in [(-1, 99, 1000), (5, 100, 1004),
                                     (50, 101, 1011), (20, 103, 1009)]:
            source = start + offset * 1000
            store.record({"id": "AAPL", "time": source, "price": price,
                          "day_volume": total}, start + 55_000)
        self.assertEqual(store.candles()[-1], {
            "time": start // 1000, "open": 100, "high": 103, "low": 100,
            "close": 101, "volume": 11, "complete": False,
        })
        store.complete_due(start + 60_000)
        self.assertTrue(store.candles()[-1]["complete"])
        self.assertIsNone(store.candles()[0]["volume"])


if __name__ == "__main__":
    unittest.main()

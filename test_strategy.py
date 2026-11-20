import unittest

from backend.strategy import MovingAverages, backtest, indicators


def candles(closes):
    return [{"time": 1000 + i * 60, "open": value, "high": value, "low": value,
             "close": value, "complete": True} for i, value in enumerate(closes)]


class StrategyTests(unittest.TestCase):
    def test_reference_ties_and_incremental(self):
        bars = candles([13, 10, 7, 13, 19, 7, 1])
        batch = indicators(bars, 2, 3)
        stream = MovingAverages(2, 3)
        self.assertEqual(batch, [stream.update(bar) for bar in bars])
        self.assertEqual([(row["short"], row["long"], row["signal"]) for row in batch],
                         [(None, None, None), (11.5, None, None),
                          (8.5, 10, None), (10, 10, None), (16, 13, "buy"),
                          (13, 13, None), (4, 9, "sell")])
        # Independent trusted reference from pandas rolling means.
        import pandas as pd
        for window, field in [(2, "short"), (3, "long")]:
            expected = pd.Series([13, 10, 7, 13, 19, 7, 1]).rolling(window).mean()
            for row, value in zip(batch, expected):
                if pd.isna(value):
                    self.assertIsNone(row[field])
                else:
                    self.assertAlmostEqual(row[field], value)

    def test_unfinished_and_future_data(self):
        bars = candles([13, 10, 7, 13, 19, 7, 1, 12])
        for end in range(1, len(bars) + 1):
            self.assertEqual(indicators(bars[:end], 2, 3), indicators(bars, 2, 3)[:end])
        bars[4]["complete"] = False
        self.assertIsNone(indicators(bars, 2, 3)[4]["signal"])
        full = backtest(bars, 2, 3)
        bars[-1]["close"] = 500
        self.assertEqual(full["history"][:-1], backtest(bars, 2, 3)["history"][:-1])

    def test_account_and_next_open(self):
        bars = candles([13, 10, 7, 13, 19, 7, 1, 12])
        bars[5]["open"] = 100
        bars[5]["high"] = 100
        bars[7]["open"] = 110
        bars[7]["high"] = 110
        result = backtest(bars, 2, 3)
        self.assertEqual([(fill["side"], fill["price"], fill["quantity"]) for fill in result["fills"]],
                         [("buy", 100, 10), ("sell", 110, 10)])
        bought = result["history"][5]
        self.assertEqual((bought["cash"], bought["shares"], bought["unrealized"]), (0, 10, -930))
        self.assertEqual(result["summary"]["cash"], 1100)
        self.assertEqual(result["summary"]["realized"], 100)
        self.assertEqual(result["summary"]["unrealized"], 0)
        for row in result["history"]:
            self.assertAlmostEqual(row["equity"], row["cash"] + row["shares"] * row["price"])
            self.assertAlmostEqual(row["equity"] - 1000, row["total_pnl"])
        pending = backtest(candles([13, 10, 7, 13, 19]), 2, 3)
        self.assertEqual(pending["orders"][-1]["status"], "pending")
        self.assertEqual(pending["fills"], [])

    def test_invalid_windows(self):
        with self.assertRaises(ValueError):
            MovingAverages(3, 2)


if __name__ == "__main__":
    unittest.main()

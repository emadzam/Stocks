"""Synthetic, multi-ticker evidence for cutoff boundary and replay checks."""
import json

from backend.market import Market

CUTOFF_MS = 1794502920000  # 2026-11-12T17:02:00Z


def seed_scan_data(market):
    examples = [
        ("AAPL", -175, 99, 1000), ("AAPL", -115, 100, 1004),
        ("AAPL", -15, 101, 1010),
        ("MSFT", -119, 200, 2000),
        ("NVDA", -125, 300, 3000),
        ("AMZN", -80, 400, 4000), ("AMZN", -10, 401, 4010),
    ]
    with market.db:
        for symbol, offset, price, volume in examples:
            source = CUTOFF_MS + offset * 1000
            payload = json.dumps({"id": symbol, "time": source, "price": price, "day_volume": volume}, sort_keys=True)
            market.db.execute("""
                INSERT OR IGNORE INTO observations
                (symbol,source_ms,received_ms,revision,price,size,payload)
                VALUES (?, ?, ?, 1, ?, NULL, ?)
            """, (symbol, source, source + 1000, price, payload))
        # This correction arrived after the cutoff and must never leak into it.
        source = CUTOFF_MS - 115000
        payload = json.dumps({"id": "AAPL", "time": source, "price": 999, "day_volume": 1004}, sort_keys=True)
        market.db.execute("""
            INSERT OR IGNORE INTO observations
            (symbol,source_ms,received_ms,revision,price,size,payload)
            VALUES ('AAPL', ?, ?, 2, 999, NULL, ?)
        """, (source, CUTOFF_MS + 1000, payload))
        # Later AAPL evidence enables an actual replay advancement in the UI.
        source = CUTOFF_MS + 5000
        payload = json.dumps({"id": "AAPL", "time": source, "price": 105, "day_volume": 1015}, sort_keys=True)
        market.db.execute("""
            INSERT OR IGNORE INTO observations
            (symbol,source_ms,received_ms,revision,price,size,payload)
            VALUES ('AAPL', ?, ?, 1, 105, NULL, ?)
        """, (source, source + 1000, payload))


if __name__ == "__main__":
    market = Market("data/scan-test.sqlite3")
    seed_scan_data(market)
    market.db.close()

from backend.market import Market


def seed():
    market = Market("data/browser-test.sqlite3")
    try:
        for source_ms, price, size in [(1794502805000, 201, 10), (1794502865000, 202, 15)]:
            market.record(
                {"id": "AAPL", "time": source_ms, "price": price, "last_size": size},
                received_ms=source_ms + 1000,
            )
    finally:
        market.db.close()


if __name__ == "__main__":
    seed()

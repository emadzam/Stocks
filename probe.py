import asyncio
import json
import time

from yfinance import AsyncWebSocket

from backend.market import SYMBOL


async def main():
    received = asyncio.Event()
    def sample(message):
        if message.get("id") != SYMBOL or received.is_set():
            return
        receipt = time.time_ns() // 1_000_000
        print(json.dumps({"received_ms": receipt, "observation": message}), flush=True)
        received.set()

    async with AsyncWebSocket(verbose=False) as feed:
        await feed.subscribe(SYMBOL)
        print(f"Subscribed to {SYMBOL}. Waiting for a Yahoo Finance observation.", flush=True)
        listener = asyncio.create_task(feed.listen(sample))
        try:
            await asyncio.wait_for(received.wait(), timeout=20)
        finally:
            listener.cancel()
            await asyncio.gather(listener, return_exceptions=True)


if __name__ == "__main__":
    import sys
    try:
        asyncio.run(main())
    except TimeoutError:
        sys.exit("Timed out waiting for an AAPL observation.")

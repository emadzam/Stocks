# Part 4.1 data pipeline

```text
Yahoo Finance WebSocket -> FastAPI ingest -> SQLite -> FastAPI WebSocket -> Vue chart
                                             |
                                             +-> recorded arrival order -> replay chart
```

`observations` stores the raw payload, source and backend receipt timestamps,
price, size, and a numbered revision. For this single-symbol feed, the app
groups observations by symbol and source millisecond. It drops identical
payloads and treats changed payloads for the same timestamp as revisions.
Distinct source events sharing a timestamp can therefore be merged.

`candles` stores one row per symbol and UTC minute, with OHLC, nullable volume,
and a completion flag. The newest revision at each timestamp is ordered by
source time. A late observation can update an already complete minute. When
running volume totals are supplied, the candle uses the increase from the
previous minute's last total. A missing baseline or decrease produces unknown
volume. If a candle has only per-update sizes, those sizes are summed when all
are present. Live field availability still needs to be checked.

Replay filters by source time and rebuilds up to the latest 1,000 matching
observations in arrival order in a separate in-memory database. A range that
starts inside a minute can show partial coverage for that minute.

## Part 4.2

Completed one-minute candles -> Python SMA calculation -> close-time crossover
order -> next available candle open fill -> account valuation at candle close.
The Vue strategy panel draws two SMA lines and confirmed crossover markers,
then displays orders, fills, account balances, and valuation history.

Short and long windows are configurable whole numbers. Warm-up values are
unavailable. Equal averages retain the previous side. A first comparable pair
establishes a side, and only a subsequent side change triggers an order.
Unfinished candles are excluded from confirmed signals and account simulation.
Each saved run contains its input candles, settings, orders, fills, and account
history in the SQLite `strategy_runs` table. A run is an independent simulated
account, starting with the requested cash and no shares.

The simulator buys as many whole shares as cash permits and closes the position
on a sell signal. Orders awaiting a final next-bar open remain pending. Zero
fees, zero slippage, unlimited liquidity, and no short selling are assumed.
Gaps fill at the next available bar. No forced end-of-test liquidation occurs.
Valuations use weighted average cost and the latest completed close.

Recorded backtests use at most the latest 240 stored minutes. Each minute is
rebuilt using only source observations before its end and receipts at or before
that end. Later corrections are excluded from earlier decisions. Missing minutes
are omitted and the next available bar supplies the simulated next-open fill.
The synthetic strategy dataset is based on the supplied hand example, extended
to exercise more fills.

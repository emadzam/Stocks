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

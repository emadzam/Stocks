# Part 4.1 — Market Data and the Dashboard

## What I built

I built a local dashboard for AAPL using Vue, FastAPI, and SQLite. I used
TradingView Lightweight Charts to show one-minute candlesticks and volume.
The Sample view uses the CSV from class. The Live view connects to Yahoo
Finance and shows the feed status, when the latest data was sent and
received, and whether the candle is still forming. The Replay view lets me
pick a UTC time range and play back saved observations.

## How I handled the data

I used the source timestamp to decide which candle an update belongs to
and saved the receipt timestamp so replay could follow the order the
updates actually came in. I ignore exact duplicates. If the payload changes
for the same ticker and source timestamp, I save it as a revision and
recalculate the affected candle. This also lets a late update correct an
earlier candle. One limitation is that two distinct updates with the same
source timestamp can be treated as revisions of each other.

## What I checked

- **Connection.** I clicked **Check connection** and got HTTP 200 with
  `status: ok` from FastAPI.
- **Sample chart.** I compared the history response with the three CSV rows.
  The candle at 14:31 UTC showed open 102, high 104, low 100, close 101, and
  volume 850.
- **SQLite and replay.** Three SQLite tests passed. They covered duplicates,
  revisions, late updates, replay, and volume calculation. The browser
  checks also passed for a saved replay range, an empty range, and the
  unavailable-feed message.

## Live test and limitations

In my 59-second demo, the Yahoo Finance source time advanced to 01:40:27 UTC
and the status changed to **Receiving updates**. SQLite saved a $355.47
observation and a $355.49 revision for that source timestamp. The chart
showed $355.49, and I also demonstrated Replay. Neither payload included
usable volume. Live shows volume as unavailable, and the Sample tab shows
volume from the synthetic class CSV.

## Links

- [GitHub repository](https://github.com/emadzam/Stocks)
- [Tested source commit `edfe157`](https://github.com/emadzam/Stocks/commit/edfe157416c682d79429d4a176be4cda4638beea)
- [Design notes](https://github.com/emadzam/Stocks/blob/edfe157416c682d79429d4a176be4cda4638beea/docs/design-pipeline.md)
- [Verification notes](https://github.com/emadzam/Stocks/blob/edfe157416c682d79429d4a176be4cda4638beea/docs/verification.md)
- [Part 4.1 demo video (59 seconds)](https://github.com/emadzam/Stocks/raw/766ec634f79f75cd062a78984b832ea99cfe159a/part-4.1-demo.mp4)

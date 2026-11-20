# Part 4.2 verification

## Indicator checks

Python calculates the two configurable SMAs using completed closes. Warm-up
values are unavailable. Ties retain the previous side, and the first comparable
pair establishes a side without creating a signal.

The supplied closes 13, 10, 7, 13, 19, 7, 1 with windows 2 and 3 produce:

| Completed bar | Short SMA | Long SMA | Signal |
| --- | --- | --- | --- |
| 1 | unavailable | unavailable | none |
| 2 | 11.5 | unavailable | none |
| 3 | 8.5 | 10 | none |
| 4 | 10 | 10 | none |
| 5 | 16 | 13 | buy |
| 6 | 13 | 13 | none |
| 7 | 4 | 9 | sell |

Tests match both lines against pandas rolling means and crossovers against
the course hand calculation. Batch and incremental values agree, including
warm-up gaps and ties. Prefix checks confirm that future data does not change
earlier results. Unfinished candles do not confirm signals.

## Accounting and execution

Each run starts an independent long-only simulated account. Buys use available
cash for whole shares and sells close the position. Fills use the next available
bar's open with zero fees/slippage and sufficient assumed liquidity. A final
signal remains pending without a next bar. Open positions are marked to the last
close without forced liquidation. Results and inputs are saved in SQLite by ID.

A known example buys 10 at $100, then sells 10 at $110. Expected and observed
cash are $1,100 with $100 realized profit, zero shares and zero unrealized P&L.
Each history row reconciles cash plus position value with equity and initial
cash plus total P&L.

Orders label the signal bar's start, and confirmation occurs at its close.
Fill timestamps use the next available bar's start. Account-history timestamps
also label bar starts, while valuation prices use their closes.

Recorded bars use source observations before each bar end and receipts at or
before it. An after-cutoff $999 correction is excluded in the regression test,
leaving the earlier closes at $100 and $101.

## Demonstrated recorded run

The local saved run is `4d9b75b1-5309-4cac-ab32-b05412154515`.
Its frozen input is bundled in `backend/data/recorded-aapl-demo.json` with
as-of-close provenance. Choose **Recorded AAPL demo · fixed historical sample**,
windows 2/3 and $1,000 cash to reproduce it offline.

| Measure | Observed result |
| --- | --- |
| Completed candles / fills | 136 / 61 |
| Ending cash / open shares | $299.5172 / 2 |
| Final valuation price | $350.4895 |
| Equity | $1,000.4962 |
| Realized / unrealized P&L | $0.4962 / $0 |
| Return | 0.04962% |
| Maximum drawdown | approximately 0.2653% |

The source is a short, sparse sample of saved Yahoo observations. Current
recorded runs use at most 240 stored minutes. Gaps fill at the next available
bar. Costs, liquidity and sampling limitations make these results insufficient
to establish future profit. The synthetic fixture is labeled separately and
produces a large loss under these rules; it checks calculations.

- [Synthetic strategy screenshot](evidence/part2-synthetic-backtest.png)
- [Recorded-history screenshot](evidence/part2-recorded-backtest.png)

## Automated checks and demo

All 19 Python tests passed, and pip check reported no broken requirements.
The Part 2 browser check passed for controls, chart/account history, invalid
windows and saved-run retrieval. It also verifies the bundled recorded sample's
136 candles, 61 fills and $1,000.4962 ending equity. GitHub Actions runs the
project's Python and browser checks on pushes and pull requests.

`part-4.2-demo.mp4` is a 50-second silent browser demonstration assembled at four
frames per second from actual captures of the running application. It shows
the synthetic SMA reference, orders/fills, account/indicator history, and the
recorded AAPL backtest. API retrieval matches the saved result, the browser
reported no JavaScript errors, and the encoded duration was verified.

The submitted source commit's remote workflow result is linked in report.md.

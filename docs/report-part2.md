# Part 4.2 — Indicators, Simulated Trading, and Backtesting

## What I built

I added two simple moving averages to my AAPL workstation. I can choose the
short and long windows, and the chart shows both SMA lines and their crossover
markers. I used windows of 2 and 3 for the class example.

I connected the crossovers to a long-only simulated account. An upward crossover
creates a buy order, and a downward crossover creates a sell order. The dashboard
shows orders, fills, cash, shares, equity, and realized and unrealized profit or
loss. Each backtest starts with its own cash balance, and the results are saved
in SQLite with a run ID.

## My design choices

I confirm signals only after a candle closes. The first values stay unavailable
until there are enough completed candles. Equal averages keep their previous
side, so a tie does not create another crossover.

For simulated execution, I fill an order at the next available candle's opening
price. Buys use the available cash for whole shares, and sells close the
position. I assume zero fees, zero slippage, and enough liquidity. A signal on
the last candle stays pending if there is no next candle. I label the signal
timestamp as the signal bar's start, while the signal is confirmed at its close.

For recorded AAPL backtests, I rebuild each minute using only observations
received by that minute's closing boundary. Corrections received afterward
cannot change an earlier decision. The synthetic sample is labeled separately.

## What I checked

- I compared both SMAs with pandas rolling averages and the hand example from
  class. The upward crossover had averages of 16 and 13, and the downward
  crossover had averages of 4 and 9.
- Batch and incremental calculations matched, including warm-up gaps and ties.
  An unfinished candle did not produce a confirmed signal.
- In a known accounting test, buying 10 shares at $100 and selling them at $110
  changed $1,000 into $1,100, with $100 realized profit and no shares left.
  I also checked that cash plus position value equals account equity.
- All 19 Python tests passed. Browser checks passed for the chart, account
  history, input validation, and retrieval of saved results.
- GitHub Actions runs the automated checks on pushes and pull requests.
  The final workflow result is linked below.

## Results and limitations

The recorded run shown in my demo used 136 completed candles and 61 fills.
Starting with $1,000, it ended with about $1,000.50 in equity, including an open
position of two shares. I included that fixed historical sample in the project
so the result can be reproduced offline. New recorded runs use at most
240 stored minutes. There are gaps, and the next available bar supplies the
simulated fill. The synthetic sample is useful for checking the calculations,
and its result should be interpreted as a test example.

The results depend on the selected period and my execution assumptions. Fees,
slippage, limited liquidity, and a larger dataset could change the outcome.
This backtest does not establish future trading performance.

## Links

- [GitHub repository](https://github.com/emadzam/Stocks)
- [Submitted source commit `695d740`](https://github.com/emadzam/Stocks/commit/695d74081611942afa00e30c07da59a32e3114e5)
- [Design notes](https://github.com/emadzam/Stocks/blob/695d74081611942afa00e30c07da59a32e3114e5/docs/design-pipeline.md)
- [Part 4.2 verification](https://github.com/emadzam/Stocks/blob/695d74081611942afa00e30c07da59a32e3114e5/docs/part2-verification.md)
- [Automated checks for this source version](https://github.com/emadzam/Stocks/actions/runs/44649984595)
- [Part 4.2 demo video (50 seconds)](https://github.com/emadzam/Stocks/raw/695d74081611942afa00e30c07da59a32e3114e5/part-4.2-demo.mp4)

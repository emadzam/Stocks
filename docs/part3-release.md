# Part 3 release verification — December 3, 2026

Submitted source: `4a10337e82f28564322f13083072fa9fd200bc26`.

## Clean checkout

Created `data/part3-clean-checkout` with `git clone --no-hardlinks .` after
committing the source. Confirmed `backend.__file__` points into that checkout,
not the original source. It contains no `.env`, private key, existing market
database or installed Python packages.

Reused the existing Python 3.12.14 interpreter and existing `.deps` dependencies
as requested. Bootstrap used `site.addsitedir` for those installed dependencies,
then ran `python -m unittest -v` through `runpy` from the clean checkout. All
24 tests passed. This verifies source independence from local data/settings;
fresh dependency installation is separately exercised by GitHub Actions.

The bundled runtime has no `npm` command. Installed exactly the declared Vue
3.5.13 and Lightweight Charts 5.0.8 dependencies in the checkout using bundled
pnpm with `install --ignore-scripts --lockfile=false`. An initial offline
attempt was blocked by sandbox symlink permissions; the approved normal install
succeeded. No dependency versions or tracked files changed.

Started the clean checkout on port 18781 with `MARKET_OFFLINE=1`,
`OPENAI_API_KEY=''`, and a new `data/clean-start.sqlite3`. SQLite initialized
successfully. Browser scripts `tests/part2.cjs` and `tests/review.cjs` passed:
chart rendering, indicators, account table, validation, fixed offline recorded
sample, saved-run retrieval, PNG/candle request binding and actual missing-key
error. `git status --short` in the clean checkout was empty afterward.

## Publication

The final supplied recording, `Screen Recording 2026-12-03 191458.mp4`, is
published unchanged as `part-4.3-demo.mp4` at the submitted source commit.
Public download returned HTTP 200. It is 141.44 seconds; the student explicitly
requested keeping the full recording. No separate process screencast is included,
following the student's clarification that they do not want one.

The report links the exact source commit, demo, supporting evidence and
[GitHub workflow](https://github.com/emadzam/Stocks/actions/runs/47235488812).
The source commit includes screenshots, mocked checks and the opt-in live test
scripts. Real provider observations and mock-only scanner/session limitations
remain distinguished. Credentials, local data and dependencies are ignored.

The source workflow completed successfully. It passed dependency installation,
all 24 Python tests, chart/backtest browser tests, chat history/restart and
chart-consistency tests, paper-trading/voice failure checks, recorded scans and
Scanner/Decision/session browser checks. CI uses mocked providers for the
automated model-dependent paths; earlier live observations remain documented
separately.

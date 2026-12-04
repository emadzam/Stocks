# Part 4.3 verification — December 3, 2026

## Configuration

Reused Python 3.12.14 from the current Codex runtime and local `.deps` packages.
Confirmed `openai==3.52.0`, `openai-agents==0.24.0`; `pip check` found no broken
requirements. No package installation or version change was required.
The backend now reads allowed OpenAI settings from root `.env` with UTF-8 BOM
support. Process environment takes precedence. `git check-ignore .env` passed.
The key was never printed or included in source. Restart is required after edits.

## Deterministic and browser checks

`python -m unittest test_part3 -v`: four new tests passed. They cover a matching
AI BUY/crossover, next-open fill, matching SELL, realized P&L, WAIT, persistence,
mode binding, repeated delivery, invalid probabilities, unavailable provider,
unfinished candles and a slow decision arriving after Stop. Voice SDK request
binding and missing-key handling are tested with a fake client. These are mocks.

`node tests/part3.cjs` passed against the isolated mock server: synthetic chart,
AI order queued, repeated bar suppressed, missing voice key and denied microphone
visible in the UI, resources cleaned up and no page errors.

Evidence: [mock paper bot](evidence/part3-paper-mock.png),
[voice unavailable](evidence/part3-voice-unavailable.png).

## Real provider observations

A real Responses API request returned `connection ok` using the saved backend key.
`RUN_LIVE_PART3=1 node tests/live_part3.cjs` passed against the real main backend.
The real Agents SDK invoked rule lookup and chart assessment. A real vision model
received the browser PNG and matching candle data and returned a structured BUY.
The real paper-cycle Decision request included cash/shares/equity and indicators.
It also returned BUY, but there was **no confirmed SMA crossover**. The application
skipped the order, leaving cash/equity $1,000 and shares zero.

Observed mismatch: the model's explanation incorrectly claimed a crossover on
the three-candle synthetic sample. The first comparable SMA relationship is not
a crossover under this application's rule. The deterministic gate prevented a
simulated action. This is an actual live-provider limitation, not a mocked result.

Evidence: [real vision review](evidence/part3-live-vision.png),
[real paper cycle and checked skip](evidence/part3-live-paper.png).
Full local JSON responses are in ignored `data/part3-live-review.json` and
`data/part3-live-paper.json`. Sample candles remain explicitly synthetic.

## Voice and remaining submission work

The first real voice attempt established a connection but the automated transcript
matcher timed out because it did not recognize the numeric formatting. The rerun
checked actual response-completion events and succeeded. The real Realtime model
said: “Your simulated account currently shows $1000 in cash and zero shares.”
WebRTC stats recorded 31,963 incoming audio bytes and 13,466 outgoing audio bytes;
response status was completed. Disconnect returned the UI to Disconnected.
Evidence: [real voice response](evidence/part3-live-voice.png).
The input microphone in that automated test was synthetic. The student then
confirmed a spoken reply in their real microphone/listening check. They reported
Spanish replies, so voice instructions now explicitly default to English and
switch languages only on request. A fresh voice connection is required for that
instruction change. The supplied recording `Screen Recording 2026-12-03 191458.mp4`
was subsequently reviewed and confirms the English voice reply after reconnecting.
The spoken balance reply correctly reports $1,000 cash/equity, zero shares and
no realized or unrealized gains. Microphone narration and assistant audio are
both captured.

Release update: the clean checkout and all 24 tests passed; chart/backtest and
review browser checks passed, and the source GitHub workflow is green. The demo
is published and `report.md` links its exact source commit and accessible video.
The completed Part 2 report is preserved in `docs/report-part2.md`. The student
explicitly declined a separate process screencast. See `part3-release.md` for
the final release evidence and the full recording's duration.

Reference: [OpenAI WebRTC call API](https://developers.openai.com/api/reference/resources/realtime/subresources/calls/methods/create/).

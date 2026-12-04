# Chat panel and chart consistency — December 3, 2026

Reused the existing Vue chat panel, SQLite conversation routes and read-only SDK
agent. Each Send captures the current PNG, candles, ticker, data mode, candle
duration, SMA settings and capture time in a single request. No trading controls
or execution logic were changed for this task. Credentials stay on the backend.

Added agent instruction: for an unclear request such as “Should I wait?”, read
the relevant rules, explain WAIT briefly, and ask whether the user wants a fresh
assessment of the displayed chart. Do not call the chart assessment tool or
invent a recommendation before that explicit request. Answer in English unless
the user asks otherwise. Rule explanations alone must not trigger assessment.

The chat shows assistant text plus expandable actual tools/results. Its assessment
cards now identify the ticker as well as chart time, choice and probabilities.
The shared Current chart decision card receives its choice, selected-choice
probability, explanation and PNG preview from the same successful tool result.
It is explicitly labeled the latest successful assessment of the displayed data.
Missing probabilities show unavailable. No new decision marker was introduced.

Before applying a result, the browser checks the current view generation, exact
numerical chart/settings identity, result snapshot ID consistency, ticker, source
and chart time. A stale response stays in its chat turn and is labeled as belonging
to an earlier snapshot. It cannot overwrite the current chart card or its image.
Changing displayed data hides the old card. A failed tool request leaves the
previous successful card intact and visibly reports the error in the chat/tool
record. Successful chat assessments also synchronize the standalone result JSON.

## Verification performed

- `node --check frontend/dashboard.js` passed.
- `python -m unittest test_review_agent -v`: all four tests passed.
- `node tests/chat_panel.cjs` passed against `tests.chat_server` on port 18771.
  This is an explicitly mocked provider with real SDK function tool execution.
  Checked rule/ambiguous questions without an assessment; BUY probability 0.7
  identical in tool/chat/chart; actual PNG preview; provider failure; a modified
  MSFT result rejected from the AAPL card; and a slow response after switching
  to Replay excluded from the current chart. Browser evidence is in
  `evidence/chat-panel-mock.png` and `evidence/chat-delayed-snapshot.png`.
- `RUN_LIVE_PART3=1 node tests/live_chat_panel.cjs` passed on the real app at
  port 8000. The script makes real paid provider calls and no trading requests.
  The rule question called only read_workstation_rules (twice). “Should I wait?”
  called only read_workstation_rules and asked for permission to assess the chart.
  The explicit assessment called rules then request_chart_assessment, returning
  AAPL, chart time 1794234720, WAIT with buy 0.3/sell 0.1/hold 0.2/wait 0.4.
  Chat text reported these exact values, and the shared card showed WAIT/0.4.
  Numerical chart evidence was the clearly labeled three-candle synthetic sample.
  The actual provider was not mocked. Local full results are saved in ignored
  `data/chat-panel-live.json`. Screenshots: `evidence/chat-panel-live.png` and
  `evidence/chat-panel-live-response.png`.

Observed model limitation: its narrative still described a potential crossover
despite the deterministic signal being null on the first comparable SMA point.
Choice/probability agreement between tool and UI passed; this does not establish
the model's chart interpretation is correct. No trading actions were performed.

CHECK: reused installed SDK versions and the existing environment verified in
`agent-setup.md`. TAKE ACTION: no dependencies needed changing. VERIFY: unit,
mock browser and real-provider checks above passed. The dashboard backend was
restarted to load the updated agent instructions. Refresh the browser to load
the current chart card and binding checks. No commit was made in this task.

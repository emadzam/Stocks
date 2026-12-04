# Conversation comparison verification

## December 3, 2026 recheck

Reused the existing conversation store and latest-successful assessment lookup;
no dependency change or duplicate comparison implementation was needed. New chat
now also clears the old conversation's current-chart decision/image preview.
Browser checks additionally assert that the shared chart card matches the new
tool's returned choice and selected-choice probability.

History lives in SQLite `conversations` and `chat_turns` (normally
`data/market.sqlite3`). The browser stores only `stocks.conversation` in local
storage. Each message carries that ID; the backend loads its turns and retrieves
the latest successful tool assessment matching the snapshot ticker and mode.
Its full result and chart time are passed separately alongside the last 20 turns.
Failed assessments and other tickers/modes are excluded. Refresh reloads the ID
and turns, while the chart resets to Sample and old PNGs are not restored.
Restart retains completed history in the same database, marking unfinished
requests interrupted. New chat generates a new ID; it does not delete old chats.

### Checks and observed results

- `python -m unittest test_conversations test_review_agent -v`: five tests passed,
  including ticker/mode isolation, failed-result exclusion and database restart.
- `node tests/chat_history.cjs`: all three exact requested questions passed in
  one mocked-provider SDK conversation. Earlier BUY probabilities 0.7/0.1/0.2
  changed to HOLD 0.2/0.1/0.7 after moving replay from 17:00 to 17:01 UTC. Both
  times and the new chart card were verified. Refresh restored the three turns.
- Restarted only `tests.chat_server` on the same SQLite database, then ran
  `CHAT_TEST_PHASE=restart node tests/chat_history.cjs`. Saved turns reloaded;
  New chat had no earlier assessment after requesting a new one. These fixtures
  are synthetic and explicitly use mocked providers. Existing screenshots
  `chat-01.png` through `chat-05-new-chat.png` were refreshed.
- The same three questions were also run through the real SDK/vision provider
  using actual recorded AAPL replay. The first question called only
  `read_workstation_rules`. Questions 2 and 3 each called rules and assessment.
  Question 2 returned WAIT at **2026-11-12T22:31:00Z** (1794522660), probabilities
  buy 0.1/sell 0.1/hold 0.3/wait 0.5, with no earlier assessment.
  After displaying a later replay snapshot, question 3 returned SELL at
  **2026-11-12T22:33:00Z** (1794522780), probabilities
  buy 0.05/sell 0.7/hold 0.1/wait 0.15. Its previous result exactly matched
  question 2. The response identified both epoch chart times and the change
  from WAIT to SELL; the comparison cards displayed the UTC times and full
  returned probabilities. The current chart card updated to SELL/0.7.
  No choice/probability mismatch was observed between tool, response and cards.

Real evidence: `comparison-live-1.png`, `comparison-live-2.png`,
`comparison-live-3.png` and `comparison-live-chart.png` under `docs/evidence`.
The three real tool results were recovered from persisted SQLite into ignored
`data/comparison-live.json` after a test harness issue: the script tried to fill
the hidden replay form after refresh had reset the view to Sample. A separate
earlier run also needed a selector fix when both choices were WAIT. These were
test harness failures; the completed comparison and screenshots remained saved.
The replay-form selector flow is corrected in `tests/live_comparison.cjs`.
The optional follow-up real-provider New chat launch was declined and was not
run. New chat isolation is verified through the running mocked-provider UI and
the persistence tests; it is not claimed as a new real-provider observation.

No dependency installation was required. No trade was submitted by these checks.
The historical verification below describes the original November checks.

Tested on November 19, 2026 using the running Vue/FastAPI interface, the real
Agents SDK function-tool invocation path, a disposable SQLite database, and a
mock provider. No real OpenAI request was made. The backend launch environment
had no API key. All mocked responses are explicitly labeled in the screenshots.
No new package or dependency version change was needed for this feature.

## Observed questions in one conversation

The ticker was AAPL and the mode was Replay throughout these three questions.
The first assessment displayed the synthetic recorded candle at
2026-11-12T17:00:00Z with a $201 close. Before the next assessment the replay
range was changed to the 17:01 candle with a $202 close.

| Question | Tools observed | Result |
| --- | --- | --- |
| What does WAIT mean in this app? | read_workstation_rules | Explained that WAIT remains in cash and creates no order. No assessment tool ran. |
| Run the decision on the chart I'm looking at. What do you recommend? | read_workstation_rules, request_chart_assessment | Mock choice buy. Probabilities buy 0.7, sell 0.1, hold 0.2. Reported no earlier assessment. |
| Run a new decision for this chart and compare it with the earlier assessment. | read_workstation_rules, request_chart_assessment | Mock choice hold. Probabilities buy 0.2, sell 0.1, hold 0.7. Earlier result exactly matched the first assessment. Both 17:00 and 17:01 UTC were displayed. |

The chart time and price changed before the third question. The request
snapshot hashes differed. The browser assertions compared the returned choices,
probabilities, previous result, and chart times. The comparison cards matched
the tool results. No mismatch was observed in these mock-provider checks.
Actual model tool selection, natural-language accuracy, and provider
probabilities remain unverified until a real API key is configured.

## History and New chat

- Refreshing restored all three turns using the browser's saved conversation ID.
- The test backend was stopped and started with the same SQLite database.
  A browser restored from its storage state loaded the same three turns.
- New chat created a different ID and displayed no earlier turns.
- Asking for another comparison in that new conversation returned no earlier
  assessment, although the original conversation remained stored.
- A Python persistence check also covered duplicate request IDs, a concurrent
  pending request, source-mode isolation, missing probabilities, and interrupted
  requests after restart. All 12 project Python tests passed.

The browser stores only the active conversation ID in local storage. SQLite
stores question text, candle metadata, chart time, image hash, and actual tool
results. Images are not saved in conversation history. Each next request loads
its conversation's turns and selects the latest successful assessment matching
the ticker and mode. Clearing browser storage or choosing New chat starts
separate history. A restart preserves history if the database is retained.
The chart selection itself resets to Sample on refresh.

## Screenshots

- [WAIT rule response](evidence/chat-01.png)
- [First assessment](evidence/chat-02.png)
- [Comparison showing both times and exact probabilities](evidence/chat-03.png)
- [First displayed chart](evidence/chat-chart-02.png)
- [Later displayed chart](evidence/chat-chart-03.png)
- [History restored after backend restart](evidence/chat-04-after-restart.png)
- [New chat has no earlier assessment](evidence/chat-05-new-chat.png)

## Repeat the interface check

Using the existing backend environment, run `python -m tests.chat_server`.
This separate test server on port 18771 patches only the model transport. Run
`node tests/chat_history.cjs` with the Playwright/browser variables documented
in the project verification notes. Restart that test server with the same
database, then run the browser script with `CHAT_TEST_PHASE=restart`.
The GitHub Actions workflow includes both phases.

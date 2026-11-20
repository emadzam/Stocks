# Conversation comparison verification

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

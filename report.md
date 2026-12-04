# Part 4.3 — AI-Assisted Trading and Interaction

## What I built

For this part, I added AI features to my market workstation. I kept the Vue frontend, FastAPI backend, SQLite database, and SMA strategy from Part 2. All trading in my application is simulated.

My Decision API sends the chart image, candle values, SMA calculations, and simulated account information to the model. It returns a buy, sell, hold, or wait choice, an explanation, limitations, and probabilities when available. My backend checks the response before it can create an order.

The paper bot combines the AI choice with my SMA crossover strategy. A buy requires an upward crossover and no current shares. A sell requires a downward crossover and an existing position. If they disagree, or the response is invalid, the bot skips the action. Orders fill at the next available completed candle's opening price, using whole shares and zero fees or slippage. The dashboard shows the decision, the action taken or skipped, and the resulting account.

## Chat, vision, and voice

I connected a chat panel to the OpenAI Agents SDK. The agent reuses my rule lookup and chart assessment functions as tools. It can explain the rules or assess the chart currently on screen. Sending a message captures the chart image and its candle data together. The vision model receives the image with the numerical context so its assessment refers to the same snapshot.

The chat shows the answer and an expandable record of actual tool results, including errors. The chart card uses the same returned choice and probability. A delayed response for another snapshot cannot replace the current chart result. If I ask an unclear question like “Should I wait?”, the assistant explains WAIT and asks whether I want a new assessment.

I also added two-way voice through OpenAI's Realtime API. Voice receives the chart values, rules, and account information from the start of the call. It cannot place orders, and I reconnect when I want it to receive a newer chart. The API key stays in the backend's ignored `.env` file.

## History and scanner controls

Chat history and tool results are stored in SQLite. The browser remembers the conversation ID, so completed messages survive a refresh or backend restart. The agent can compare assessments for the same ticker and data mode. New chat starts separate history and clears the old assessment display.

My Scanner Agent reads saved watchlist observations. It selects complete, non-stale charts with rising closes, ranked by percentage increase and then ticker, with a default limit of three. The backend checks each selection and passes the original saved image to a Decision Agent. That agent reads the rules before assessing it. Selection does not automatically mean buy.

Run once, Start, and Stop control these scans. The defaults are 60 seconds between completed cycles, five maximum cycles, and 20 model calls, including Decision API calls. Cycles run one at a time. The activity log separates late, failed, and duplicate results and keeps one completed assessment per candidate per cycle.

## What I checked

I checked invalid responses, unavailable services, unfinished candles, repeated requests, microphone denial, and stopping while a response was running. The controlled tests confirmed that duplicate deliveries did not create extra assessments and that no new calls started after Stop or the call limit.

I also tested real model connections. In one sample-chart test, the model returned BUY and incorrectly described a crossover. My computed SMA signal did not confirm it, so the application skipped the order. The account stayed at $1,000 with zero shares. This showed why I needed application checks in addition to the model's explanation.

In a real chat comparison using recorded AAPL data, the first assessment was WAIT with probability 0.5 at 22:31 UTC. After displaying a later snapshot, it returned SELL with probability 0.7 at 22:33 UTC. The earlier result was available to the agent, both chart times appeared, and the probabilities matched the tool results and chart display.

The real voice connection returned an account-grounded reply. The automated audio test used a synthetic microphone, and my screen recording also captured a real spoken question and the assistant's English reply. It correctly reported $1,000 cash, zero shares, and no realized or unrealized gains. Voice initially answered in Spanish, so I changed its instructions to default to English and confirmed the change after reconnecting.

## Limitations

The scanner WAIT, empty-list, slow-response, and duplicate-delivery tests used clearly labeled synthetic evidence and mocked providers. The real chat, vision, paper-decision, and voice checks were separate. I have not verified a real scanner session. Model explanations can still be wrong, and probabilities are not calibrated forecasts. Voice context stays fixed during each call, and simulated fills assume no fees or slippage.

I verified the submitted source in a separate clean checkout with no API key or existing database. All 24 Python tests passed. The browser checks also passed for charts, account calculations, saved results, and the missing-key response. I reused the installed Python environment and installed the declared frontend dependencies in that checkout. The automated GitHub workflow is linked below.

## Repository and evidence

- [GitHub repository](https://github.com/emadzam/Stocks)
- [Submitted Part 3 source commit `4a10337`](https://github.com/emadzam/Stocks/commit/4a10337e82f28564322f13083072fa9fd200bc26)
- [Application demo — full recording](https://github.com/emadzam/Stocks/raw/4a10337e82f28564322f13083072fa9fd200bc26/part-4.3-demo.mp4). The recording is 2 minutes 21 seconds, longer than the assignment's 30–60-second target.
- [Automated checks for the submitted source](https://github.com/emadzam/Stocks/actions/runs/47235488812)
- [Clean-checkout and release verification](https://github.com/emadzam/Stocks/blob/main/docs/part3-release.md)
- [Part 3 checks and screenshots](https://github.com/emadzam/Stocks/blob/4a10337e82f28564322f13083072fa9fd200bc26/docs/part3-verification.md)
- [Chat comparison checks](https://github.com/emadzam/Stocks/blob/4a10337e82f28564322f13083072fa9fd200bc26/docs/chat-verification.md)
- [Chat/chart consistency checks](https://github.com/emadzam/Stocks/blob/4a10337e82f28564322f13083072fa9fd200bc26/docs/chat-panel-verification.md)
- [Scanner checks](https://github.com/emadzam/Stocks/blob/4a10337e82f28564322f13083072fa9fd200bc26/docs/scanner-agent-verification.md)
- [Session controls and activity log checks](https://github.com/emadzam/Stocks/blob/4a10337e82f28564322f13083072fa9fd200bc26/docs/session-verification.md)

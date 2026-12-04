# Read-only agent verification — December 3, 2026

Reused the existing `Market chart reviewer` in `backend/review_agent.py`.
No new chat UI, duplicate application functions, packages or environments were
introduced. The existing chat interface from earlier work remains available.

## Registered function tools

- `read_workstation_rules`: “Read and explain the workstation rules when asked
  about SMA crossovers, simulated fills, data limitations, or permitted chart
  assessments. Use this before explaining an assessment.” It delegates to
  `lookup_rules`, shared with `GET /api/rules`. Its strict object schema requires
  a `topic` enum (`all`, `sma`, `execution`, `data`, `assessment`) and disallows
  additional properties. The Python default is `all`; SDK strict schema still
  requires the model to supply that field.
- `request_chart_assessment`: “Request a new advisory buy, sell, hold, or wait
  decision when the user asks to assess the captured chart. Uses only the chart
  image and candles bound to this request. Returns the actual Decision API
  result or error. Cannot submit orders or change an account.” Its strict schema
  is an empty object with no model-supplied chart arguments. It delegates to
  `assess_chart`, shared with `POST /api/decision`.

The agent has these two tools only. Neither invokes the paper execution API.
The browser synchronously captures the PNG and numerical candles with symbol,
source, duration, SMA windows and capture time. `POST /api/chart-review` validates
this as an immutable ChartSnapshot and binds it to the tool context. A SHA-256
snapshot ID accompanies the result. This proves request consistency, not that
the client image independently matches Yahoo data. PNG images and numerical
context reach the same model request. API credentials remain on the backend.

Actual results and sanitized errors appear in `tool_results`. A repeated chart
assessment call in the same context reuses its first decision. Missing keys and
provider/validation exceptions are surfaced rather than replaced with a fake
decision. Credential-like strings are redacted in errors.

## Commands and observations

Using the running backend's Python 3.12.14 interpreter documented in
`agent-setup.md`, with `$env:PYTHONPATH` set to this project's `.deps`:

```powershell
& $backendPython -m unittest test_review_agent -v
& $backendPython -c "import backend,json; from backend.review_agent import build_agent; print(json.dumps([dict(name=t.name,description=t.description,schema=t.params_json_schema) for t in build_agent().tools],indent=2))"
$env:DASH_TEST_URL='http://127.0.0.1:18778'
node tests/review.cjs
```

The browser command used bundled Playwright via `DASH_PLAYWRIGHT` and installed
Edge via `DASH_EDGE`, against the running isolated backend with an explicitly
empty key. All four Python tests passed: tool/schema contract, exact delegation
and result forwarding, snapshot identity and reuse, tool errors/missing key,
image/candle model-request binding and malformed-input rejection. Browser PNG,
sample closes `[102,101,104]`, source/duration binding and the actual backend
missing-key response passed. No chat request was needed for these checks.

The existing real-provider evidence from earlier on December 3 was inspected:
`data/part3-live-review.json` has `ok=true`, successful rule and assessment tool
results, and the same snapshot ID
`f39383b4a2cb5b01566cd278a50df02ad96062287837b22081eaacfe4a530565`
on both. A real model returned BUY. This was a real browser capture and Agents
SDK/vision request on explicitly synthetic sample candles, not a mocked provider.
The model incorrectly described a crossover; see `part3-verification.md` for the
observed limitation and execution gate. Tool connectivity does not establish
the model's interpretation is correct.

No further real API call is required to establish this tool wiring: it already
has a successful real-provider observation. Model outputs on other charts and
provider availability can vary. No new real provider request was made during
this recheck. Dependency CHECK already confirmed openai 3.52.0 and Agents 0.24.0
with a clean pip check; TAKE ACTION was unnecessary. No restart is needed.

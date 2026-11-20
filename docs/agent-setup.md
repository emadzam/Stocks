# Read-only chart agent setup

The backend uses Python 3.12.14 at
`C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1117-835-0_26.1117.835.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe`.
Its project package directory is `.deps`, added through `PYTHONPATH`.

## CHECK and approved change

The initial `python -m pip check` returned `No broken requirements found.`
Neither SDK distribution was installed. Dry-run resolution with the existing
requirements found a conflict between websockets==17.4 and the Agents SDK's
websockets>=15,<17 requirement. The student approved websockets==16.1.1 and
the two requested SDK pins, retaining all other installed package versions.

## Commands used

All commands below use the interpreter identified above as `python`.

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) '.deps')
python -m pip install --dry-run --report data/openai-setup-plan.json --target .deps openai-agents==0.24.0 openai==3.52.0
python -m pip install --dry-run --target .deps -r requirements.txt openai-agents==0.24.0 openai==3.52.0
python -m pip install --upgrade --target .deps -c data/backend-constraints.txt openai-agents==0.24.0 openai==3.52.0 websockets==16.1.1
```

The first installation hit a Windows access error replacing
`.deps/annotated_types/__pycache__`. The backend was stopped. A list of missing
distributions plus websockets was generated from the resolved package report,
excluding already installed packages, and the installation was retried with:

```powershell
python -m pip install --no-deps --upgrade --target .deps -r data/openai-missing.txt
```

That retry also encountered a Windows access error, in a pywin32 example cache.
The obsolete websockets folder and 17.4 distribution metadata were removed
within the verified project `.deps` path to complete the approved downgrade.
The following command then completed successfully, retaining existing folders:

```powershell
python -m pip install --no-deps --target .deps -r data/openai-missing.txt
```

The installer warned that existing adodbapi, agents, cache and bin folders were
retained. Runtime verification was used to check the resulting installation.
The MCP dependency imports Windows pywin32 modules through package path files.
Since `PYTHONPATH` alone does not process those files, `backend/__init__.py`
calls `site.addsitedir` on the same existing `.deps` directory.

## VERIFY commands and observed package results

```powershell
python -c "import backend; from openai import AsyncOpenAI; from agents import Agent, Runner, function_tool; import importlib.metadata as m; print({n:m.version(n) for n in ['openai','openai-agents','websockets']})"
python -m pip check
python -m unittest -v
```

The imports passed and printed openai 3.52.0, openai-agents 0.24.0 and
websockets 16.1.1. The post-install pip check returned
`No broken requirements found.`, matching the clean baseline. Comparison with
the baseline constraints found no unrelated package version changes.

The browser test with the API key explicitly unset passed for PNG capture,
the matching source/candles in the same request, and the actual missing-key
response. The Part 1 and Part 2 browser scripts also passed after this setup.

All 11 Python tests passed. They verify the registered names, descriptions and
input schemas, shared function calls, snapshot identity, result/error forwarding,
request-local decision reuse, malformed snapshot rejection, and the existing
market/strategy behavior. The Decision API transport is mocked for these checks.
The first direct tool test used the older generic context wrapper and failed.
It was corrected to use this SDK version's `ToolContext`, then passed.

The backend was restarted after dependency installation and startup changes.
Live provider model selection and real tool orchestration remain pending.

## Tool contract

- `read_workstation_rules` accepts an enumerated rule topic. It calls
  `lookup_rules`, also used by `GET /api/rules`.
- `request_chart_assessment` accepts no model-supplied chart arguments. Its
  context contains the validated, immutable snapshot. It calls `assess_chart`,
  also used by `POST /api/decision`.
- Each result includes the bound snapshot hash. Tool errors are returned with
  their exception type, message, and provider status when present. Credential
  values are redacted.
- The capture control sends the browser chart PNG and numerical candles in one
  request. Source, duration, capture time and SMA windows accompany the image.
  This binding is request consistency, not independent market-data attestation.
- The agent has no database or execution tools. SDK tracing is disabled for
  these requests. API keys are read only from the backend environment.

## Remaining live verification

A real backend API key and provider calls are required to verify model
availability, image interpretation, actual model tool selection, and live
structured decision output. The previous key pasted in chat should be
replaced before use. No key is stored in this project.

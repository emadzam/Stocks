# Read-only chart agent setup

## Recheck — December 3, 2026 (current environment)

CHECK identified running backend PID 8020 using Python 3.12.14 at
`C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe`,
starting `-m uvicorn app:app --host 127.0.0.1 --port 8000`.
The existing interpreter has equal `sys.prefix` and `sys.base_prefix`; it is
not a new virtual environment. Both distributions and imported modules reside
in `C:/Users/emadre/OneDrive/Desktop/stocks/.deps`, loaded by the backend's
`site.addsitedir`. Checks set `PYTHONPATH` to that same directory.

Commands actually used from the project root (the interpreter variable below
abbreviates the same absolute executable used in each invocation):

```powershell
Get-Content AGENTS.md
Get-Content requirements.txt
Get-Content backend/__init__.py
Get-Content docs/agent-setup.md
Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -match 'uvicorn.*app:app' } | Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json
$backendPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
$env:PYTHONPATH = (Join-Path (Get-Location) '.deps')
& $backendPython -c "import backend,sys,importlib.metadata as m; print('Interpreter:',sys.executable); print('Python:',sys.version.split()[0]); print('Prefix:',sys.prefix); print('Base prefix:',sys.base_prefix); [print(n,m.version(n),m.distribution(n).locate_file('')) for n in ('openai','openai-agents','websockets')]; print('Agents requirements:',m.requires('openai-agents')); print('OpenAI Python:',m.metadata('openai').get('Requires-Python')); print('Agents Python:',m.metadata('openai-agents').get('Requires-Python'))"
& $backendPython -m pip check
& $backendPython -c "import backend; from openai import AsyncOpenAI; from agents import Agent,Runner,function_tool; import openai,agents; import importlib.metadata as m; print('Imports: AsyncOpenAI, Agent, Runner, function_tool OK'); print('openai='+m.version('openai')); print('openai-agents='+m.version('openai-agents')); print('openai module:',openai.__file__); print('agents module:',agents.__file__)"
& $backendPython -m pip check
```

Observed: both packages require Python >=3.10, satisfied by 3.12.14. Agents
requires `openai>=3.0.0,<4` and `websockets>=15,<17`; installed OpenAI 3.52.0
and websockets 16.1.1 satisfy those constraints. Initial `pip check` returned
`No broken requirements found.` with exit code 0.

TAKE ACTION: installation skipped because both requested versions already match.
`requirements.txt` already pins `openai-agents==0.24.0` and `openai==3.52.0`.
No packages, dependency files or environments were changed.

VERIFY: AsyncOpenAI, Agent, Runner and function_tool imported successfully.
Printed versions: `openai=3.52.0`, `openai-agents=0.24.0`. The second `pip check`
returned `No broken requirements found.` with exit code 0, identical to CHECK.
Unresolved conflicts: none reported. No backend restart is needed for this
verification-only setup. Only documentation was updated; no commit was made.
The earlier setup history below describes the previous runtime.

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

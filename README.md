# DryRunAdvisor

DryRunAdvisor is an advisory AI application for VIL dry-run analysis.

It is intentionally separated from `VIL_Env` so gate pass/fail behavior remains deterministic and independent of AI availability.

## Current Decisions (MVP)

- Backend: Python + FastAPI
- Database: SQLite
- UI: Basic internal web chat
- Deployment: Local machine first, VM hosting later
- Safety mode: Advisory-only (no pass/fail authority)

## Core User Question Examples

- "What happened today dry run?"
- "Which manifests failed today?"
- "Why did RVDC fail yesterday?"
- "What are top recurring failures this week?"

## Integration with VIL_Env

`VIL_Env` runner sends completed run payloads to DryRunAdvisor ingest API:

- `POST /v1/runs/ingest`

Web chat uses:

- `POST /v1/chat/query`

## Documentation

Detailed requirements are in:

- `docs/requirements.md`

API and integration docs:

- `docs/api-contract-v1.md`
- `docs/runner-integration-flow.md`
- `docs/error-timeout-policy.md`
- `docs/model-and-data-residency.md`
- `docs/configuration.md`
- `docs/chat-window-index.md`

## Implementation Scaffold

- App entrypoint: `app/main.py`
- Configuration loader and policy enforcement: `app/config.py`
- Python dependencies: `requirements.txt`
- Example environment file: `.env.example`

## Quick Start

1. Open PowerShell and move to repo:
	- `Set-Location "C:/Users/CCLEMENT/Documents/repos/DryRunAdvisor"`
2. Create virtual environment (first time only):
	- `C:/Users/CCLEMENT/AppData/Local/Programs/Python/Python312/python.exe -m venv .venv`
3. Activate environment (every new terminal):
	- `.\.venv\Scripts\Activate.ps1`
4. Install dependencies:
	- `python -m pip install -r requirements.txt`
5. Create local config from template (first time only):
	- `Copy-Item .env.example .env`
6. Start API:
	- `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`
7. Verify service health:
	- `Invoke-RestMethod "http://127.0.0.1:8000/health"`
8. Open UI console:
	- `http://127.0.0.1:8000/ui`

### Local Model Notes

- Default provider is Ollama.
- Ensure Ollama is running locally at `http://127.0.0.1:11434`.
- Ensure `DRYRUNADVISOR_MODEL_NAME` in `.env` exists in `ollama list`.
- Keep `DRYRUNADVISOR_ALLOW_REMOTE_MODEL=false` for strict local-only policy.

### If You Do Not Use venv

- Use full Python path for all commands, for example:
	- `C:/Users/CCLEMENT/AppData/Local/Programs/Python/Python312/python.exe -m pip install -r requirements.txt`
	- `C:/Users/CCLEMENT/AppData/Local/Programs/Python/Python312/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`

Config precedence:

- Process environment variables (highest)
- `.env` file in repository root
- Built-in defaults from `app/config.py`

## API Scaffold Endpoints

1. `POST /v1/runs/ingest`
2. `POST /v1/chat/query`

Current status:

1. Request and response schemas are implemented.
2. Auth check is enforced when enabled by config.
3. Ingest persists run data in SQLite and returns DB-backed `ingested_run_id`.
4. Chat endpoint uses retrieval logic over stored runs with deterministic fallback.
5. Local model adapter layer is wired for Ollama and vLLM.

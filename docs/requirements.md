# DryRunAdvisor Requirements (MVP)

## 1. Purpose

DryRunAdvisor provides AI-assisted insights for dry-run executions without influencing deterministic gate verdicts.

It helps users understand:

1. What happened in recent dry-runs
2. Why failures occurred
3. Which manifests/resources are most impacted
4. What to investigate next

## 2. Product Boundaries

### In scope (MVP)

1. Ingest completed dry-run result payloads from `VIL_Env`
2. Persist normalized run data to SQLite
3. Provide browser chat for natural-language questions
4. Return advisory answers with evidence and confidence

### Out of scope (MVP)

1. Controlling gate pass/fail
2. Triggering dry-runs
3. Editing manifests or source files
4. Auto-remediation or autonomous actions

## 3. Users

1. Test automation developers
2. CI maintainers
3. Feature teams reviewing dry-run quality

## 4. Core User Stories

1. As a user, I ask "what happened today dry run" and receive pass/fail summary with key failures.
2. As a user, I ask "which manifests failed today" and receive a sorted list with counts.
3. As a user, I ask "why did RVDC fail yesterday" and receive likely causes with supporting run evidence.
4. As a user, I ask for weekly trends and receive recurring failure patterns.

## 5. Functional Requirements

### 5.1 Run Ingestion

1. Expose endpoint: `POST /v1/runs/ingest`
2. Accept versioned JSON payload
3. Validate schema and reject invalid payloads with clear error messages
4. Generate or derive `ingested_run_id` server-side when request does not contain a stable run ID
5. Store raw payload and normalized fields
6. Return ingestion status, stored identifier, and optional `ai_summary`

### 5.2 Chat Query

1. Expose endpoint: `POST /v1/chat/query`
2. Accept plain-language question and optional time range context
3. Classify intent (daily summary, failures, root-cause, trend)
4. Retrieve relevant records from SQLite
5. Generate advisory response using model + deterministic post-validation
6. Return:
   - answer text
   - confidence (`low|medium|high`)
   - evidence snippets (run IDs, manifest names, timestamps)
   - optional structured metrics

MVP intent coverage note:

1. Initial implementation supports a constrained set of deterministic query families.
2. Unknown phrasing must fall back to a safe retrieval-based overview, not free-form generation.
3. Model output is optional enhancement only and must not override retrieved facts.

### 5.3 Web Chat UI

1. Provide internal browser UI
2. Show user and assistant messages chronologically
3. Render confidence and evidence sections clearly
4. Support basic query history in session
5. Handle backend errors gracefully

Design detail:

- `docs/chat-window-index.md`

## 6. Non-Functional Requirements

1. Advisory-only: no gate-control operations
2. Deterministic fallback: if model fails, return retrieval-only summary
3. Observability: request IDs, structured logs, latency and error metrics
4. Performance target:
   - Ingest p95 < 500 ms (local)
   - Chat p95 < 5 s (local, typical daily query)
5. Reliability: service remains usable when model provider is unavailable
6. Security baseline for MVP local:
   - local-only bind by default
   - optional token auth switch for API
7. Data residency and model policy:
  - local-only model inference for sensitive run data
  - cloud-hosted model endpoints disabled by default

## 7. Safety and Guardrails

1. AI output never changes dry-run verdicts
2. AI output must be labeled advisory
3. Low-confidence answers must explicitly say uncertainty
4. No hidden tools/actions beyond configured retrieval + generation pipeline
5. All responses must include evidence references where possible

## 8. Architecture (MVP)

1. Frontend: lightweight web chat
2. Backend: FastAPI service
3. DB: SQLite
4. AI pipeline: intent -> retrieval -> generation -> response validation
5. Contract: file/API decoupling from `VIL_Env`

## 9. API Contracts (Initial)

Source of truth:

1. `docs/api-contract-v1.md`
2. `docs/runner-integration-flow.md`
3. `docs/error-timeout-policy.md`
4. `docs/model-and-data-residency.md`
5. `docs/configuration.md`

### 9.1 POST `/v1/runs/ingest`

Request (example):

```json
{
  "source": "vil_env_commit_gate",
  "schema_version": "1.0",
  "timestamp": "2026-07-02T10:15:30Z",
  "exit_code": 1,
  "gate_verdict": "FAIL",
  "duration_seconds": 71.7,
  "changed_files": ["tests/SPA2/drive_cycles/Common_Drive_Cycle/Common_Drive_Cycle.vtsoproj"],
  "manifest_selection": {
    "selected_manifests": ["Cynosure/test_manifests/RVDC.tstmanifest"],
    "selection_rules_applied": ["rule-1-vtsoproj-change", "rule-4-validate-test-units"]
  },
  "resource_set": {
    "mode": "fixed-v1-resource-set",
    "resources": ["vil_30bet1322"]
  },
  "summary": {
    "total_iterations": 1,
    "passed": 0,
    "failed": 1
  },
  "iterations": []
}
```

Response (example):

```json
{
  "ok": true,
  "ingested_run_id": "run_20260702_101530_5f2e",
  "stored_at": "2026-07-02T10:15:31Z",
  "ai_summary": {
    "headline": "1 of 1 iterations failed",
    "confidence": "medium"
  }
}
```

### 9.2 POST `/v1/chat/query`

Request (example):

```json
{
  "question": "what happened today dry run",
  "context": {
    "timezone": "Europe/Stockholm"
  }
}
```

Response (example):

```json
{
  "answer": "Today there were 14 dry-runs: 10 PASS and 4 FAIL...",
  "confidence": "high",
  "evidence": [
    {"run_id": "20260702_101530_RVDC", "manifest": "RVDC", "verdict": "FAIL"}
  ],
  "metrics": {
    "total_runs": 14,
    "passed": 10,
    "failed": 4
  }
}
```

## 10. Data Model (SQLite)

Minimum tables:

1. `runs`
   - `run_id` (PK)
   - `timestamp`
   - `gate_verdict`
   - `duration_seconds`
   - `raw_payload_json`
   - `created_at`
2. `run_iterations`
   - `id` (PK)
   - `run_id` (FK)
   - `manifest_name`
   - `resource_file`
   - `build_status`
   - `config_validation_status`
   - `dry_run_status`
   - `error_text`
3. `chat_queries` (optional MVP)
   - `id` (PK)
   - `question`
   - `answer`
   - `confidence`
   - `created_at`

## 11. Local Deployment (Phase 1)

1. Start FastAPI backend on localhost
2. Start web chat frontend locally
3. Configure `VIL_Env` runner with DryRunAdvisor URL
4. Validate ingest + chat end-to-end

## 12. VM Deployment (Phase 2)

1. Containerize backend and frontend
2. Run behind reverse proxy with TLS
3. Move to Postgres when scaling requires it
4. Add authentication and backup policy

## 13. Acceptance Criteria (MVP)

1. Runner can ingest run data successfully via API
2. Runner captures ingest response and logs `ai_summary` when returned
3. Chat answers "what happened today dry run" with correct counts
4. Chat returns failed manifests and evidence references
5. Service continues to answer with retrieval-only fallback when model is unavailable
6. No pathway exists for AI to alter gate verdicts

## 14. Phase Roadmap

### Phase 0

1. Finalize schema and API contracts
2. Build ingestion and persistence

### Phase 1

1. Ship local web chat + summary queries
2. Add confidence + evidence formatting

### Phase 2

1. Add richer trend analysis and root-cause categorization
2. Prepare VM deployment and operational hardening

### Phase 3 (optional)

1. Add constrained agentic investigation planner (advisory only)
2. Keep deterministic gate authority unchanged

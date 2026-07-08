# Configuration Specification

## Purpose

This document defines runtime configuration for DryRunAdvisor with local-only model defaults.

## 1. Environment Variables

### Core Service

1. DRYRUNADVISOR_HOST
   - Default: 127.0.0.1
   - Description: Bind address for API server
2. DRYRUNADVISOR_PORT
   - Default: 8000
   - Description: API server port
3. DRYRUNADVISOR_LOG_LEVEL
   - Default: INFO
   - Allowed: DEBUG, INFO, WARNING, ERROR

### Database

1. DRYRUNADVISOR_DB_URL
   - Default: sqlite:///./data/dryrunadvisor.db
   - Description: Database connection string

### Security

1. DRYRUNADVISOR_AUTH_ENABLED
   - Default: false
   - Allowed: true, false
2. DRYRUNADVISOR_API_TOKEN
   - Default: empty
   - Description: Bearer token required when auth is enabled

### Model Provider Policy

1. DRYRUNADVISOR_MODEL_PROVIDER
   - Default: ollama
   - Allowed: ollama, vllm
2. DRYRUNADVISOR_ALLOW_REMOTE_MODEL
   - Default: false
   - Allowed: true, false
   - Description: Must remain false for sensitive production payloads
3. DRYRUNADVISOR_MODEL_NAME
   - Default: qwen2.5:14b-instruct-q4_K_M
   - Fallback suggestion: llama3.1:8b-instruct-q4_K_M

### Local Runtime Endpoints

1. DRYRUNADVISOR_OLLAMA_BASE_URL
   - Default: http://127.0.0.1:11434
2. DRYRUNADVISOR_VLLM_BASE_URL
   - Default: http://127.0.0.1:8001

### Chat Behavior

1. DRYRUNADVISOR_CHAT_MAX_TOKENS
   - Default: 800
2. DRYRUNADVISOR_CHAT_TEMPERATURE
   - Default: 0.2
3. DRYRUNADVISOR_CHAT_TIMEOUT_SECONDS
   - Default: 20

### Ingest Behavior

1. DRYRUNADVISOR_INGEST_MAX_BODY_MB
   - Default: 10
2. DRYRUNADVISOR_INGEST_REQUIRE_SCHEMA_VERSION
   - Default: true

### Retrieval Behavior

1. DRYRUNADVISOR_RETRIEVAL_ENABLE_FTS
   - Default: true
   - Allowed: true, false
   - Description: Enables SQLite FTS5-based fallback retrieval for broader question phrasing

## 2. Mandatory Policy Validation

Service startup must enforce:

1. If DRYRUNADVISOR_ALLOW_REMOTE_MODEL is false, reject non-local model endpoints.
2. If DRYRUNADVISOR_MODEL_PROVIDER is not in allowed list, fail fast.
3. If auth is enabled and token is empty, fail fast.
4. If host is 0.0.0.0 in local development mode, log high-severity warning.

## 3. Example Local Development .env

```dotenv
DRYRUNADVISOR_HOST=127.0.0.1
DRYRUNADVISOR_PORT=8000
DRYRUNADVISOR_LOG_LEVEL=INFO

DRYRUNADVISOR_DB_URL=sqlite:///./data/dryrunadvisor.db

DRYRUNADVISOR_AUTH_ENABLED=false
DRYRUNADVISOR_API_TOKEN=

DRYRUNADVISOR_MODEL_PROVIDER=ollama
DRYRUNADVISOR_ALLOW_REMOTE_MODEL=false
DRYRUNADVISOR_MODEL_NAME=qwen2.5:14b-instruct-q4_K_M
DRYRUNADVISOR_OLLAMA_BASE_URL=http://127.0.0.1:11434

DRYRUNADVISOR_CHAT_MAX_TOKENS=800
DRYRUNADVISOR_CHAT_TEMPERATURE=0.2
DRYRUNADVISOR_CHAT_TIMEOUT_SECONDS=20

DRYRUNADVISOR_INGEST_MAX_BODY_MB=10
DRYRUNADVISOR_INGEST_REQUIRE_SCHEMA_VERSION=true
```

## 4. Example Internal VM Deployment .env

```dotenv
DRYRUNADVISOR_HOST=0.0.0.0
DRYRUNADVISOR_PORT=8000
DRYRUNADVISOR_LOG_LEVEL=INFO

DRYRUNADVISOR_DB_URL=sqlite:///./data/dryrunadvisor.db

DRYRUNADVISOR_AUTH_ENABLED=true
DRYRUNADVISOR_API_TOKEN=replace_with_internal_secret

DRYRUNADVISOR_MODEL_PROVIDER=vllm
DRYRUNADVISOR_ALLOW_REMOTE_MODEL=false
DRYRUNADVISOR_MODEL_NAME=qwen2.5-14b-instruct-awq
DRYRUNADVISOR_VLLM_BASE_URL=http://127.0.0.1:8001

DRYRUNADVISOR_CHAT_MAX_TOKENS=800
DRYRUNADVISOR_CHAT_TEMPERATURE=0.2
DRYRUNADVISOR_CHAT_TIMEOUT_SECONDS=20

DRYRUNADVISOR_INGEST_MAX_BODY_MB=10
DRYRUNADVISOR_INGEST_REQUIRE_SCHEMA_VERSION=true
```

## 5. Logging Requirements

1. Log active provider and model at startup.
2. Log whether remote model access is allowed.
3. Never log DRYRUNADVISOR_API_TOKEN value.

## 6. Contract Alignment

1. This configuration spec complements:
   - docs/model-and-data-residency.md
   - docs/api-contract-v1.md
   - docs/error-timeout-policy.md

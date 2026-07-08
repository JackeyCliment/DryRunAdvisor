# Error and Timeout Policy

## Purpose

Define expected API error behavior and timeout handling for DryRunAdvisor MVP.

## 1. Ingest Endpoint Error Contract

Endpoint: POST /v1/runs/ingest

### 1.1 Success

HTTP 200

```json
{
  "ok": true,
  "ingested_run_id": "run_20260702_101530_5f2e",
  "stored_at": "2026-07-02T10:15:31Z"
}
```

### 1.2 Client Errors

HTTP 400 for malformed JSON

```json
{
  "ok": false,
  "error_code": "bad_json",
  "message": "Malformed JSON body"
}
```

HTTP 401 for unauthorized requests (when auth enabled)

```json
{
  "ok": false,
  "error_code": "unauthorized",
  "message": "Invalid or missing bearer token"
}
```

HTTP 422 for schema validation failures

```json
{
  "ok": false,
  "error_code": "validation_failed",
  "message": "Missing required field: gate_verdict",
  "details": ["gate_verdict is required"]
}
```

### 1.3 Server Errors

HTTP 500 for unexpected failures

```json
{
  "ok": false,
  "error_code": "internal_error",
  "message": "Unexpected server error"
}
```

## 2. Chat Endpoint Error Contract

Endpoint: POST /v1/chat/query

HTTP 422 for invalid question input

```json
{
  "ok": false,
  "error_code": "validation_failed",
  "message": "question must be non-empty"
}
```

HTTP 503 when model provider unavailable and fallback disabled

```json
{
  "ok": false,
  "error_code": "model_unavailable",
  "message": "Model provider unavailable"
}
```

## 3. Timeout Policy

### 3.1 Runner Side

1. Runner controls ingest timeout via advisor-timeout-seconds.
2. Timeout should be low enough to avoid blocking gate completion.
3. On timeout, runner logs warning and continues.

### 3.2 Server Side

1. Ingest processing target p95 is below 500 ms local.
2. Chat response target p95 is below 5 seconds local.
3. Long operations should return clear timeout or degraded-response messaging.

## 4. Non-Blocking Principle

1. Advisor errors never alter deterministic gate verdict.
2. Advisor response details are captured in runner artifacts.
3. Missing ai_summary is acceptable and logged.

## 5. Observability Requirements

1. Include request correlation ID in server logs.
2. Log endpoint, status code, and latency for each request.
3. Capture validation error counts and timeout rates.

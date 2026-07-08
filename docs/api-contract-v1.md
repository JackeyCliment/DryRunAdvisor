# DryRunAdvisor API Contract v1

## Purpose

This document is the source-of-truth API contract between VIL_Env runner and DryRunAdvisor.

Version: 1.0

## 1. Ingest Endpoint

Method: POST
Path: /v1/runs/ingest
Content-Type: application/json

### 1.1 Request Contract

The runner sends deterministic gate facts plus metadata.

Required top-level fields:

1. source (string)
2. schema_version (string)
3. gate_verdict (string: PASS or FAIL)
4. exit_code (integer)
5. timestamp (ISO-8601 string)
6. duration_seconds (number)
7. changed_files (array of strings)
8. manifest_selection (object)
9. resource_set (object)
10. iterations (array)
11. summary (object)

Optional top-level fields:

1. ai_summary (any) - reserved; current ownership is AI app response

Current runner payload example:

```json
{
  "source": "vil_env_commit_gate",
  "schema_version": "1.0",
  "gate_verdict": "FAIL",
  "exit_code": 1,
  "timestamp": "2026-07-02T10:15:30.123456",
  "duration_seconds": 71.7,
  "changed_files": [
    "tests/SPA2/drive_cycles/Common_Drive_Cycle/Common_Drive_Cycle.vtsoproj"
  ],
  "manifest_selection": {
    "selected_manifests": [
      "C:/Users/CCLEMENT/Documents/repos/VIL_Env/Cynosure/test_manifests/RVDC.tstmanifest"
    ],
    "selection_rules_applied": [
      "rule-1-vtsoproj-change",
      "rule-4-validate-test-units"
    ]
  },
  "resource_set": {
    "mode": "fixed-v1-resource-set",
    "resources": [
      "vil_30bet1322"
    ]
  },
  "iterations": [
    {
      "manifest_path": "C:/Users/CCLEMENT/Documents/repos/VIL_Env/Cynosure/test_manifests/RVDC.tstmanifest",
      "manifest_name": "RVDC",
      "resource_file": "vil_30bet1322",
      "stage": "None",
      "timestamp": "2026-07-02T10:15:30.123456",
      "build": {
        "status": "SUCCESS",
        "exit_code": 0,
        "config_path": "C:/Users/CCLEMENT/Documents/repos/VIL_Env/config_env/SPA2",
        "duration_seconds": 31.2,
        "error": null
      },
      "config_validation": {
        "status": "SUCCESS",
        "valid": true,
        "error": null
      },
      "dry_run": {
        "status": "FAILURE",
        "exit_code": 1,
        "duration_seconds": 36.9,
        "log_tail": "errand failed ...",
        "error": null
      }
    }
  ],
  "summary": {
    "total_iterations": 1,
    "passed": 0,
    "failed": 1
  }
}
```

### 1.2 Response Contract

Required response fields:

1. ok (boolean)
2. ingested_run_id (string)

Optional response fields:

1. ai_summary (object or string)
2. summary (object or string) - fallback accepted by current runner
3. stored_at (ISO-8601 string)
4. warnings (array of strings)

Response example:

```json
{
  "ok": true,
  "ingested_run_id": "run_20260702_101530_5f2e",
  "stored_at": "2026-07-02T10:15:31Z",
  "ai_summary": {
    "headline": "1 of 1 iterations failed",
    "why": "Errand dry-run failed for RVDC on vil_30bet1322",
    "next_actions": [
      "Check dry-run log tail for first stacktrace",
      "Re-run with same manifest/resource after config verification"
    ],
    "confidence": "medium"
  }
}
```

## 2. Chat Endpoint

Method: POST
Path: /v1/chat/query
Content-Type: application/json

### 2.1 Request Contract

Required fields:

1. question (string)

Optional fields:

1. context.timezone (string)
2. context.time_range (object)
3. context.filters (object)

Example:

```json
{
  "question": "what happened today dry run",
  "context": {
    "timezone": "Europe/Stockholm"
  }
}
```

### 2.2 Response Contract

Required fields:

1. answer (string)
2. confidence (string: low, medium, high)

Optional fields:

1. evidence (array)
2. metrics (object)
3. warnings (array)

Example:

```json
{
  "answer": "Today there were 14 dry-runs: 10 PASS and 4 FAIL.",
  "confidence": "high",
  "evidence": [
    {
      "run_id": "run_20260702_101530_5f2e",
      "manifest": "RVDC",
      "verdict": "FAIL"
    }
  ],
  "metrics": {
    "total_runs": 14,
    "passed": 10,
    "failed": 4
  }
}
```

## 3. Compatibility Rules

1. schema_version must be validated by server.
2. Unknown fields in ingest request should be ignored, not rejected.
3. Runner treats ingest as best-effort and does not change gate verdict on API failures.
4. Runner currently accepts ai_summary from response.ai_summary and fallback response.summary.

## 4. Forward Versioning

1. Breaking changes require /v2 path.
2. Non-breaking additions can be made to /v1 as optional fields.

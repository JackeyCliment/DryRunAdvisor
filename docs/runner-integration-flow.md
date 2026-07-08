# Runner Integration Flow

## Scope

This document defines the integration sequence between VIL_Env runner and DryRunAdvisor ingest API.

## Sequence

1. Runner computes deterministic gate_result.
2. Runner calls POST /v1/runs/ingest with gate_result + source + schema_version.
3. DryRunAdvisor validates request and stores run data.
4. DryRunAdvisor returns ingest response with ok and ingested_run_id.
5. DryRunAdvisor may include ai_summary in response.
6. Runner stores advisor_ingest response details.
7. Runner copies response ai_summary into gate_result.ai_summary when present.
8. Runner persists feedback JSONL and timestamped run JSON.
9. Runner logs deterministic summary and AI summary line.

## Runner Behavior Guarantees

1. Gate verdict is deterministic and independent of advisor availability.
2. Advisor ingest is best-effort and non-blocking.
3. API errors are recorded in advisor_ingest and logs.
4. Missing ai_summary does not fail the run.

## Data Ownership

1. Deterministic fields are owned by runner.
2. ai_summary is owned by DryRunAdvisor response.
3. Runner does not generate ai_summary locally.

## Retry and Timeout

1. Current timeout is configured by runner CLI option advisor-timeout-seconds.
2. Current implementation does single-attempt send per run.
3. Future enhancement: bounded retry with exponential backoff.

## Operational Checklist

1. Start DryRunAdvisor backend.
2. Configure runner with advisor-url.
3. Execute runner dry-run.
4. Verify advisor_ingest.ok in run artifact.
5. Verify ai_summary appears when API returns it.

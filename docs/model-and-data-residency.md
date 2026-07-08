# Model and Data Residency Policy

## Decision

DryRunAdvisor uses local-only AI models for sensitive dry-run data.

No production dry-run payload is sent to cloud-hosted model providers.

## Approved Runtime Modes

### Mode 1: Local Development

1. Runtime: Ollama on localhost
2. Network: loopback/local network only
3. Data path: runner -> DryRunAdvisor -> local model runtime

### Mode 2: Internal VM Deployment

1. Runtime: Ollama or vLLM on internal VM
2. Network: internal private network only
3. Data path: runner -> DryRunAdvisor -> internal model runtime

## Approved Model Baseline

Primary quality model:

1. Qwen2.5 Instruct 14B (quantized)

Resource fallback model:

1. Llama 3.1 8B Instruct (quantized)

Optional local embeddings:

1. BGE small or BGE base (local inference)

## Hard Guardrails

1. Disable external LLM API integrations by default.
2. No outbound calls to cloud model endpoints for run content.
3. Keep telemetry local or self-hosted.
4. Bind services to localhost by default in local mode.
5. Require explicit opt-in for any remote endpoint configuration.

## Configuration Requirements

1. Model provider must be selectable via environment configuration.
2. Allowed providers list must default to local runtimes only.
3. Startup must fail fast if configured provider is not allowed by policy.
4. Logs must identify model name and runtime target for each response.

## Auditability

1. Persist model metadata for each generated answer:
   - model_name
   - runtime_type (ollama, vllm)
   - runtime_target (local or internal)
2. Persist confidence and evidence references with each answer.
3. Do not persist sensitive secrets in logs.

## Future Exception Process

Any cloud model usage requires all of the following:

1. Explicit security approval
2. Data classification approval
3. Documented redaction pipeline
4. Updated policy and architecture docs

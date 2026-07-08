# DryRunAdvisor Chat Window and Index Design

## Purpose

This document defines the MVP design for the internal chat window and the retrieval index behind it.

The goal is to make the UI simple for operators while keeping the retrieval layer deterministic, local-only, and grounded in stored dry-run data.

## Design Principles

1. Advisory only: the UI must never affect gate verdicts.
2. Local first: all chat and retrieval data stays on the local machine unless the app is explicitly deployed elsewhere.
3. Grounded answers: the assistant should answer from stored runs and evidence, not from unsupported memory.
4. Fast to use: common questions should be answerable in one screen without extra navigation.
5. Explainable: every answer should show where it came from.

## Chat Window Layout

### Primary View

The chat window should be a single page with three visible regions:

1. Conversation pane
   - Shows user questions and assistant answers in chronological order.
   - Each assistant answer shows confidence and evidence links.
2. Query composer
   - Single-line or multiline input at the bottom.
   - Enter sends the message.
   - Suggested prompts appear above the input for fast reuse.
3. Evidence and context panel
   - Shows matching runs, manifests, timestamps, and failure details.
   - Can be a right sidebar on desktop or an expandable drawer on smaller screens.

### Suggested Prompt Chips

The UI should expose a small set of operator-friendly prompts:

1. What happened today dry run?
2. Which manifests failed today?
3. Why did RVDC fail yesterday?
4. What are the top recurring failures this week?

### Answer Card Contents

Each assistant answer card should include:

1. Short answer text.
2. Confidence label: low, medium, high.
3. Evidence references.
4. Optional metrics such as total runs, pass/fail counts, or failure counts.
5. Optional warnings when the model fallback was used.

## Retrieval Index Design

The MVP index should be implemented with SQLite tables and targeted query patterns, not a vector database.

### Why Not Vector Search for MVP

1. The ingested data is already structured.
2. The common questions are operational and count-based.
3. Structured SQL is easier to validate and easier to keep local.
4. It avoids introducing an extra embedding pipeline before the product need is proven.

### Index Contents

The retrieval layer should index or query the following fields:

1. Run metadata
   - run id
   - timestamp
   - gate verdict
   - duration
2. Manifest metadata
   - manifest name
   - selected resource file
   - selection rule(s)
3. Failure signals
   - build status
   - config validation status
   - dry-run status
   - error text
4. Query history
   - question text
   - answer text
   - confidence
   - created timestamp

### Recommended Retrieval Tables

The retrieval model should use these SQLite tables:

1. runs
   - One row per ingested runner execution.
2. run_iterations
   - One row per manifest/resource iteration.
3. chat_queries
   - One row per chat request and response.

### Optional Search Enhancement

If free-text search is needed later, add SQLite FTS5 over:

1. manifest names
2. error text
3. question text
4. answer text

FTS5 should remain optional. The MVP must work without it.

## Retrieval Flow

```mermaid
flowchart LR
  U[User question] --> Q[Chat API]
  Q --> I[Index query]
  I --> D[(SQLite runs and iterations)]
  I --> M[Deterministic summary]
  M --> A[Local model adapter]
  A --> V[Answer validation / fallback]
  V --> R[Chat response]
  R --> U
```

### Step-by-Step Behavior

1. User enters a question in the chat window.
2. Backend classifies the request into an overview, manifest failure, or detail query.
3. Backend queries SQLite for matching runs and iterations.
4. Backend assembles deterministic evidence and metrics.
5. Local model may rewrite the answer for readability.
6. If the model fails or times out, the deterministic answer is returned instead.

## Current MVP Query Coverage

The current retrieval behavior is intentionally constrained to known operational query families.

### Supported Question Families

1. Daily overview
   - Example: What happened today dry run?
   - Typical output: total runs, pass count, fail count.
2. Failed manifest list
   - Example: Which manifests failed today?
   - Typical output: manifest list with failure counts.
3. Manifest failure detail
   - Example: Why did RVDC fail yesterday?
   - Typical output: recent failure evidence and likely cause from stored error fields.

### Handling of Unknown or Broad Questions

1. If question phrasing does not map to a supported family, the service falls back to a generic deterministic overview.
2. The local model does not replace retrieval logic; it can only rewrite retrieved facts.
3. If model rewrite fails, the deterministic retrieval answer is returned unchanged.

### Why This Constraint Exists

1. Improves factual correctness for operational workflows.
2. Keeps behavior testable and predictable during MVP.
3. Reduces hallucination risk for sensitive data.
4. Allows gradual expansion of intents without breaking existing reliable paths.

## UI Data Contract

The UI should expect the `/v1/chat/query` response to provide:

1. answer
2. confidence
3. evidence
4. metrics
5. warnings

The UI should not assume that a model-generated answer will always be present.

## Non-Goals

1. Full conversational memory across sessions beyond stored query history.
2. Agentic investigation or autonomous actions.
3. External vector database services for MVP.
4. Direct editing of test assets or gate control from chat.

## Implementation Notes

1. Keep the chat window visually simple and operator-focused.
2. Show evidence before embellishment.
3. Prefer deterministic SQL queries for summaries and counts.
4. Treat local model generation as optional enhancement, never as source of truth.
5. Persist chat queries so common operator questions can be analyzed later.

## Open Questions

1. Should evidence appear inline under each answer, or in a separate side panel by default?
2. Should the chat history persist only for the current browser session in MVP, or across browser restarts?
3. Which FTS5 fields, if any, are worth enabling in the first implementation?

# RepoPilot Architecture

## Data flow

```mermaid
flowchart TD
    A[Local path / Git URL] -->|ingestion_service| B[RepositorySnapshot on disk]
    B -->|indexing_service| C[(CodeDocument / CodeChunk)]
    D[Issue: title + description] --> E[context_service: build query]
    C --> F[hybrid_retrieve: lexical BM25 + fake/real embeddings + RRF fusion]
    E --> F
    F --> G[RetrievalEvidence]
    G --> H[LLMProvider.analyze_issue -> IssueAnalysis]
    H --> I[LLMProvider.create_plan -> RepairPlan]
    I --> J[LLMProvider.propose_patch -> PatchProposal]
    J --> K[patch_apply: parse + validate + write in disposable workspace]
    K --> L[SandboxRunner.run_command: detected validation commands]
    L -->|fail, retry allowed| J
    L -->|pass| M[compute_confidence -> FinalRunResult]
    L -->|fail, exhausted| M
```

## Explicit state machine

`app/agents/state_machine.py` defines `RunState` and an adjacency table of
legal transitions. `AgentRunOrchestrator` (`app/services/agent_run_service.py`)
is the only place that drives transitions, and every transition is persisted
as a `RunEvent` row before proceeding. See ADR 0001.

## Modules

| Path | Responsibility |
|---|---|
| `app/core/config.py` | Typed settings, all tunables env-driven |
| `app/models/` | SQLAlchemy ORM entities (10 tables) |
| `app/indexing/` | Ignore rules, path safety, discovery, language detection, hashing, Python AST symbol extraction, chunking |
| `app/retrieval/` | BM25 lexical search, embedding provider abstraction, RRF hybrid fusion |
| `app/agents/` | LLM provider abstraction, fixture-oracle eval provider, state machine, confidence heuristic |
| `app/sandbox/` | SandboxRunner implementations (fake/local/docker), command policy, project detection, patch parsing/application |
| `app/services/` | Ingestion, indexing, context building, agent orchestration — the actual business logic |
| `app/api/` | FastAPI routers (thin — delegate to services) |
| `app/evaluation/` | Pure metric functions used by `scripts/run_evals.py` |
| `frontend/` | React + TypeScript + Vite UI |
| `evals/tasks/` | Six seeded fixture bugs with known-good patches |
| `tests/{unit,integration,security,e2e}` | 60 automated tests |

## Why this shape

The project is organized so that **safety-critical logic lives in small,
independently-testable modules** (`indexing/safety.py`, `sandbox/command_policy.py`,
`sandbox/patch_apply.py`) rather than being inlined into the orchestrator.
The orchestrator (`agent_run_service.py`) is intentionally the least
"clever" file in the codebase: it calls out to typed functions and persists
their results, so that a reviewer can audit each step in isolation.

## What is deliberately NOT here

- No Kafka/Kubernetes/Redis/Celery — nothing in this project's actual
  concurrency or scale requirements justified them.
- No hand-rolled multi-language parser — Python gets real AST-based symbol
  extraction; every other language gets an honestly-labeled line-window
  fallback (see `app/indexing/chunker.py`).
- No pgvector — embeddings are stored as JSON on `CodeChunk.embedding` for a
  SQLite-first deployment; swapping in pgvector for Postgres deployments is
  a schema/index change, not an architecture change, and is left as a
  documented next step rather than implemented-but-unverified.

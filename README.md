# RepoPilot

**An evaluation-first AI software engineering agent.** RepoPilot ingests a
Git repository, indexes its code, takes a natural-language issue, retrieves
relevant context, proposes a patch, applies it in a disposable sandbox, runs
the project's real test/lint commands, and reports a result that is backed
by execution evidence — never a model's self-reported "it works."

> Generated code is only a proposal. Execution evidence determines whether
> the proposal is trusted.

There is no live demo deployment (see [Deployment](#deployment)) and no
fabricated screenshots — the numbers in this README come from actually
running the test suite and evaluation harness in this repository.

## Table of contents

- [Architecture](#architecture)
- [Core workflow](#core-workflow)
- [Key features](#key-features)
- [Evaluation philosophy](#evaluation-philosophy)
- [Security model](#security-model)
- [Quickstart](#quickstart)
- [Environment variables](#environment-variables)
- [Local development](#local-development)
- [Docker](#docker)
- [API usage examples](#api-usage-examples)
- [Running evaluations](#running-evaluations)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [Limitations](#limitations)
- [Roadmap](#roadmap)

## Architecture

```mermaid
flowchart LR
    U[User] -->|ingest repo| I[Ingestion service]
    I --> S[(RepositorySnapshot)]
    S --> IDX[Indexing pipeline]
    IDX --> DB[(CodeDocument / CodeChunk)]
    U -->|submit issue| ISS[Issue]
    ISS --> RET[Hybrid retrieval: BM25 + embeddings + RRF]
    DB --> RET
    RET --> AG[Agent state machine]
    AG --> PATCH[Patch proposal]
    PATCH --> SBX[Disposable sandbox: apply + validate]
    SBX -->|fail, retry| PATCH
    SBX -->|pass or exhausted| RES[FinalRunResult: diff + evidence + confidence]
```

Full data flow and module breakdown: [ARCHITECTURE.md](ARCHITECTURE.md).

## Core workflow

1. **Ingest** — local path or public Git URL → immutable snapshot on disk,
   original repository never touched.
2. **Index** — discover files (respecting `.gitignore`-style exclusions and
   a `.repopilotignore`), extract Python symbols via `ast`, chunk everything
   else with a documented line-window fallback, persist with content hashes
   for incremental re-indexing.
3. **Analyze the issue** — extract suspected components/identifiers,
   generate hypotheses.
4. **Retrieve** — hybrid lexical (BM25) + semantic (pluggable embedding
   provider) search fused with reciprocal rank fusion, bounded by a context
   budget, with bounded import-based expansion.
5. **Plan and propose a patch** — typed `RepairPlan` → typed `PatchProposal`
   (unified diff).
6. **Validate in a disposable sandbox** — parse/validate the diff, apply it
   inside a workspace copy (never the original), run the project's *actual*
   detected test/lint commands, capture exit codes and output.
7. **Revise** — on failure, feed back the evidence and retry, bounded by
   `MAX_AGENT_ITERATIONS` (default 3).
8. **Report** — status, diff, evidence, an execution-evidence-based
   confidence label, unresolved risks, and honest limitations.

## Key features

- Explicit, typed, auditable agent state machine (not an opaque loop) — [ADR 0001](docs/decisions/0001-explicit-state-machine.md)
- Hybrid retrieval with reciprocal rank fusion — [ADR 0002](docs/decisions/0002-hybrid-retrieval.md)
- Execution evidence gates every success claim — [ADR 0003](docs/decisions/0003-execution-evidence-gates-success.md)
- Three-tier sandbox trust model (fake / local-unsafe / Docker) — [ADR 0004](docs/decisions/0004-sandbox-trust-model.md)
- Deterministic demo mode: runs and is testable with **zero paid API calls**
- Path-traversal, symlink-escape, and command-injection defenses with
  dedicated security tests

## Evaluation philosophy

A run is not successful because the model says it is successful. Six seeded
fixture bugs (`evals/tasks/`) exercise the full ingest → index → retrieve →
patch → validate pipeline with **real subprocess execution** of `pytest`.
`scripts/run_evals.py` produces JSON/CSV/Markdown reports with retrieval
hit@k, patch-apply rate, validation-pass rate, end-to-end resolution rate,
average iterations, and a `false_success_rate` sanity metric that would
catch a regression of the evidence-gating invariant. See
[Running evaluations](#running-evaluations) for real numbers from this repo.

## Security model

Full threat model in [SECURITY.md](SECURITY.md). Summary: repository content
is always untrusted data; the command allowlist is closed and derived only
from manifest detection, never from free text (defeats prompt injection in
READMEs/comments/tests); patches are validated for path-traversal and
size before being applied inside a disposable workspace copy; Docker is the
only backend recommended for untrusted repositories, and — stated
candidly — its container isolation could not be exercised end-to-end in the
environment this repository was built in because no Docker daemon was
available there (`docker --version` failed at build time; see
[ADR 0004](docs/decisions/0004-sandbox-trust-model.md)).

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pip install gitpython anthropic docker   # optional-but-used integrations
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Backend is now at `http://localhost:8000` (`/docs` for OpenAPI UI). Frontend:

```bash
cd frontend
npm install
npm run dev
```

Frontend dev server proxies `/api` to `http://localhost:8000` (see
`frontend/vite.config.ts`).

## Environment variables

See [.env.example](.env.example) for the full annotated list (storage,
database, LLM provider, embedding provider, ingestion/patch/agent limits,
sandbox backend and resource limits). Every value has a safe default in
`app/core/config.py` — nothing is required to run in demo mode.

## Local development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full pre-PR checklist
(ruff, mypy, pytest, frontend build/lint, eval harness).

## Docker

```bash
docker compose up --build
```

Builds and runs the FastAPI backend (`docker/backend.Dockerfile`, SQLite by
default, non-root user) and the built React frontend behind nginx
(`docker/frontend.Dockerfile`), proxying `/api/` to the backend container.

**Honesty note:** `docker compose` could not be built/run in the environment
this repository was authored in, because no Docker daemon was available
there. The Dockerfiles and compose file are written and reviewed but not
executed end-to-end in this build — see [Verification results in the build
report] for exactly what *was* run.

## API usage examples

```bash
# Ingest a local repository
curl -X POST localhost:8000/api/v1/repositories \
  -H 'Content-Type: application/json' \
  -d '{"path": "/path/to/repo", "display_name": "my-repo"}'

# Index the resulting snapshot
curl -X POST localhost:8000/api/v1/snapshots/<snapshot_id>/index

# Submit an issue
curl -X POST localhost:8000/api/v1/issues \
  -H 'Content-Type: application/json' \
  -d '{"snapshot_id": "<snapshot_id>", "title": "...", "description": "..."}'

# Run the agent
curl -X POST localhost:8000/api/v1/issues/<issue_id>/runs

# Inspect the result
curl localhost:8000/api/v1/runs/<run_id>
curl localhost:8000/api/v1/runs/<run_id>/events
curl localhost:8000/api/v1/runs/<run_id>/evidence
curl localhost:8000/api/v1/runs/<run_id>/diff
```

Full OpenAPI docs at `/docs` once the backend is running.

## Running evaluations

```bash
python scripts/run_evals.py
```

Writes `evals/reports/eval_report.{json,csv,md}`. This uses the
**fixture-oracle provider** (`app/agents/fixture_provider.py`) — clearly
documented as an evaluation-only oracle that returns each fixture's
pre-authored patch rather than a general-AI-generated one — so the harness
exercises the real apply/validate pipeline without a paid LLM. Configure
`LLM_PROVIDER=anthropic` to evaluate real patch *generation* quality
separately (this is not wired into `run_evals.py` by default, since fixture
tasks assume a known-good patch for the oracle path; see
[Next improvements](#roadmap)).

## Running tests

```bash
pytest -q            # unit + integration + security + e2e
ruff check .
mypy app
```

## Project structure

```
app/            FastAPI backend (api, core, db, models, schemas, services,
                agents, retrieval, indexing, sandbox, evaluation, observability)
frontend/       React + TypeScript + Vite UI
tests/          unit / integration / security / e2e
evals/          fixture tasks + generated reports
scripts/        run_evals.py
docs/decisions/ ADRs
docker/         Dockerfiles + nginx config
```

## Limitations

Stated candidly, not buried:

- **Docker sandbox unverified end-to-end**: implemented, unit-tested for
  command construction, but no Docker daemon was available to run a real
  container in this build environment.
- **Embeddings are a labeled placeholder**: `FakeDeterministicEmbedder` is a
  deterministic hash-based bag-of-words vector, not a production semantic
  embedding. Real semantic retrieval quality requires configuring a real
  `EMBEDDING_PROVIDER`, which is not implemented (only the abstraction is).
- **No pgvector**: embeddings are stored as JSON; a Postgres+pgvector index
  is a reasonable next step, not implemented here.
- **General patch generation depends on a real LLM provider**: the default
  `FakeDeterministicProvider` honestly declines to synthesize novel patches
  outside the evaluation fixtures rather than fabricate one.
- **Tree-sitter is not used**: non-Python languages get a documented
  line-window chunking fallback rather than true symbol-aware chunking.
- **No multi-tenant auth/rate-limiting** — out of scope for this project.
- **Not deployed**: no public URL; see [Deployment](#deployment) in the
  accompanying build report for exactly what local verification was run.

## Roadmap

Prioritized:

1. Verify `DockerRunner` against a real daemon; add a CI job with Docker-in-Docker.
2. Implement a real `EMBEDDING_PROVIDER` (e.g. Voyage/OpenAI/Anthropic-adjacent
   embeddings API) behind the existing abstraction.
3. Add pgvector-backed semantic index for Postgres deployments.
4. Tree-sitter-based symbol extraction for JS/TS/Go.
5. A second, LLM-backed evaluation mode that scores real patch *generation*
   (not just apply/validate) against the fixture tasks, separate from the
   fixture-oracle harness.
6. WebSocket/SSE endpoint for live run-event streaming instead of frontend polling.

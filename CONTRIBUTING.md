# Contributing to RepoPilot

## Local setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pip install gitpython anthropic docker
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Before opening a PR

```bash
ruff check .
mypy app
pytest -q
cd frontend && npm run build && npx eslint src --ext .ts,.tsx
python scripts/run_evals.py
```

All of the above must pass. CI (`.github/workflows/ci.yml`) runs the same
commands.

## Code style

- Small, focused modules over god-objects (see `app/` structure).
- Every new tunable (limit, timeout, provider selection) goes through
  `app/core/config.py`, never a hardcoded constant buried in business logic.
- No silent `except Exception: pass`. If you must catch broadly, log or
  re-raise with context.
- New agent-visible types go in `app/schemas/agent.py` as Pydantic models,
  not loose dicts.
- Security-relevant changes (patch application, sandboxing, command policy)
  need an accompanying test in `tests/security/`.

## Adding a new fixture evaluation task

1. Create `evals/tasks/<id>/repo/` with the buggy fixture code.
2. Add `evals/tasks/<id>/task.json` (title, description, expected_files,
   validation_command).
3. Add `evals/tasks/<id>/expected_patch.diff` — generate it with
   `diff -u --label a/<path> --label b/<path> before after`, don't hand-write
   hunk headers.
4. Run `python scripts/run_evals.py` and confirm the new task appears with
   real (not assumed) results.

## ADRs

Significant architectural decisions belong in `docs/decisions/NNNN-title.md`
following the existing template (Status / Context / Decision / Consequences).

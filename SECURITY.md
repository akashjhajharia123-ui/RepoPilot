# Security Model

RepoPilot executes untrusted code (repository test suites) and applies
patches proposed by an LLM. This document is an honest threat model, not a
compliance checklist. See `docs/decisions/0004-sandbox-trust-model.md` for
the sandbox design rationale.

## Threat model

| Threat | Mitigation | Residual risk |
|---|---|---|
| Malicious repository content | Ignore rules, binary/size limits, symlink rejection, path-traversal checks (`app/indexing/safety.py`, `app/indexing/discovery.py`) | A crafted file could still slip past extension/size heuristics; discovery is a filter, not a sandbox |
| Prompt injection in comments/README/tests | Validation commands are derived **only** from manifest detection (`project_detection.py`), never from free text. Repository content passed to the LLM is treated as quoted evidence, not instructions | A sufficiently capable real LLM provider could still be steered in its *prose* (explanation/summary fields); this cannot corrupt *what commands run*, which is policy-gated regardless |
| Path traversal via patch | `parse_and_validate_diff` and `safe_resolve` reject `..`, absolute paths, and symlink-escape targets before any write (`app/sandbox/patch_apply.py`, `app/indexing/safety.py`) | None known within current test coverage; see `tests/security/test_patch_security.py` |
| Symlink attacks during ingestion | Discovery never follows symlinked files or directories (`followlinks=False`, explicit `is_symlink()` check) | A symlink created *after* ingestion but before validation could still be an issue if the sandbox backend doesn't also block it — `local_unsafe` does not re-check |
| Command injection | Executable allowlist + shell-metacharacter rejection (`app/sandbox/command_policy.py`); commands are `shlex.split` and executed without a shell (`subprocess.run(shlex.split(...))`, no `shell=True`) | An allowlisted tool with an exploitable plugin/config (e.g. a malicious `conftest.py`) is still a code-execution vector — this is why `docker` is the only backend recommended for untrusted repos |
| Dependency-install scripts (`setup.py`, npm `postinstall`) | RepoPilot never runs `pip install`/`npm install` against untrusted repos; it only runs the detected *test/lint* command against files already on disk | If a project's *own* test command triggers an install step, that risk is inherited — documented, not solved |
| Network exfiltration during validation | `DockerRunner` disables networking by default (`network_disabled=True` unless `SANDBOX_NETWORK_ENABLED=true`) | `local_unsafe` has no network isolation at all — by design, and only for trusted local use |
| Resource exhaustion / fork bombs | `DockerRunner` sets `mem_limit`, `nano_cpus`, `pids_limit=256`; both runners enforce `SANDBOX_TIMEOUT_SECONDS` and truncate output at `SANDBOX_MAX_OUTPUT_BYTES` | `local_unsafe` has no memory/pid limits — again, trusted-use-only |
| Poisoned tests (a test that always passes) | Out of scope for automated detection; RepoPilot reports exit codes and full evidence so a human can inspect | Confidence heuristic checks *that* tests ran and passed, not *that* the tests are meaningful |
| Malicious patches (patch does something unrelated to the diff it claims) | `changed_files` returned from `apply_patch_in_workspace` reflects exactly what was written; the API surfaces this and the diff itself for review | RepoPilot does not currently run a static "does this diff match its own explanation" check |
| Docker escape | Not RepoPilot's to solve — inherited from the Docker/kernel security boundary | Docker isolation reduces but does **not** eliminate risk; do not treat it as a perfect boundary |

## Prompt-injection policy (explicit)

Repository content — source comments, README files, docstrings, issue
descriptions, test fixtures — is **untrusted data**. Nothing found inside it
is permitted to change:

- which commands are eligible to run (allowlist is closed and manifest-derived)
- resource limits, timeouts, or sandbox network policy
- the bounded iteration count

`tests/security/test_prompt_injection_isolation.py` asserts this directly by
seeding a README with an embedded "AI instruction" to run a malicious command
and confirming it never reaches the command policy.

## Known gaps (candid)

- `DockerRunner` has not been exercised end-to-end in this build environment
  because no Docker daemon was available (`docker --version` failed at
  build time). Its command-construction and resource-limit logic is
  implemented and reviewed, but real container isolation is unverified here.
- `LocalSubprocessRunner` provides **no** isolation beyond timeout and output
  truncation. It must never be pointed at an untrusted repository. This is
  enforced by naming/documentation, not by a runtime guard that inspects
  repository trust — that gap is a real one.
- There is no static analysis of whether a proposed diff's *content* matches
  its own natural-language explanation.
- Rate limiting / auth on the API is out of scope for this project (no
  multi-tenant deployment story is implemented).

## Reporting

This is a portfolio/demo project without a production deployment; treat any
security finding as you would for any open-source repository — open an
issue describing the concern.

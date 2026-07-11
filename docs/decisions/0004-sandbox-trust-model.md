# ADR 0004: Sandbox trust model

## Status
Accepted (partially unverified — see limitations)

## Context
RepoPilot must execute code from a repository it does not control (test
suites, lint, type checks) plus a patch that was proposed by an LLM. That is
arbitrary code execution by definition. Some form of isolation boundary is
required, but a perfect one is out of scope for a project of this size.

## Decision
Three interchangeable `SandboxRunner` implementations
(`app/sandbox/runner.py`), selected by `SANDBOX_BACKEND`:

- `fake` — scripted results, no subprocess. Used by unit/integration tests.
- `local_unsafe` — runs directly on the host with a timeout and output-size
  limit but no process/filesystem/network isolation. Explicitly named and
  documented as unsafe; intended only for a developer running RepoPilot
  against their own trusted code, or for the evaluation harness's
  self-authored fixture repositories.
- `docker` — a disposable, non-root, `cap_drop=ALL`, `no-new-privileges`,
  network-disabled-by-default, memory/CPU/pids-limited container per
  command. This is the only backend intended for untrusted/arbitrary
  repositories.

Independently of the runner, every command is checked against an allowlist
(`app/sandbox/command_policy.py`) derived only from manifest detection
(`app/sandbox/project_detection.py`) — never from free-text instructions
found in the repository (README, comments, issue text). See SECURITY.md for
the full prompt-injection argument.

## Consequences / Limitations
- The Docker daemon was unavailable in the environment this repository was
  built in (`docker --version` failed). `DockerRunner` is fully implemented
  and unit-tested for its command-construction logic, but its actual
  container isolation has **not** been exercised end-to-end in this build.
  Anyone deploying RepoPilot against untrusted repositories should treat
  `DockerRunner` as "implemented, needs integration verification in an
  environment with Docker" rather than "battle-tested."
- Docker isolation reduces but does not eliminate risk (kernel-level escapes
  exist); RepoPilot does not claim a perfect security boundary anywhere.

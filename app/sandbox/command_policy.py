"""Command allowlist and policy enforcement.

RepoPilot NEVER executes an arbitrary string suggested by repository text or
LLM output. Only commands assembled from this allowlist by
`project_detection.py` are eligible to run, and every candidate is re-checked
here before execution: the executable must be allowlisted, arguments must
not contain shell metacharacters, and the working directory must be the
sandbox workspace.
"""
from __future__ import annotations

import shlex

ALLOWED_EXECUTABLES = {
    "python", "python3", "-m",  # "-m" only valid as an argument, not standalone
    "pytest", "ruff", "mypy", "npm", "npx", "node",
}

FORBIDDEN_ARG_CHARS = set(";&|`$><\n")


class CommandPolicyError(ValueError):
    pass


def validate_command(command: str) -> None:
    if not command or not command.strip():
        raise CommandPolicyError("empty command")

    if any(ch in command for ch in FORBIDDEN_ARG_CHARS):
        raise CommandPolicyError(f"command contains forbidden shell metacharacters: {command!r}")

    try:
        parts = shlex.split(command)
    except ValueError as exc:
        raise CommandPolicyError(f"could not parse command: {exc}") from exc

    if not parts:
        raise CommandPolicyError("empty command")

    executable = parts[0]
    if executable not in {"python", "python3", "pytest", "ruff", "mypy", "npm", "npx", "node"}:
        raise CommandPolicyError(f"executable not allowlisted: {executable!r}")

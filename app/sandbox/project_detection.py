"""Detects project type from manifest files and infers a bounded, honest
validation command strategy. RepoPilot never invents a command the project
cannot support: each command is only proposed if its trigger manifest/script
exists, and the reason is recorded for auditability.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class ValidationCommand:
    command: str
    reason: str


def detect_validation_commands(root: Path) -> list[ValidationCommand]:
    commands: list[ValidationCommand] = []

    if (root / "pyproject.toml").exists() or (root / "pytest.ini").exists() or (root / "setup.py").exists():
        commands.append(
            ValidationCommand("python -m pytest -q", "Python project detected (pyproject/pytest/setup.py)")
        )
        if _ruff_configured(root):
            commands.append(ValidationCommand("ruff check .", "ruff configuration found"))
        if (root / "mypy.ini").exists() or _has_pyproject_section(root, "[tool.mypy]"):
            commands.append(ValidationCommand("mypy .", "mypy configuration found"))
    elif (root / "requirements.txt").exists():
        commands.append(ValidationCommand("python -m pytest -q", "requirements.txt found, assuming pytest"))

    package_json = root / "package.json"
    if package_json.exists():
        import json

        try:
            data = json.loads(package_json.read_text())
            scripts = data.get("scripts", {})
        except Exception:
            scripts = {}
        if "test" in scripts:
            commands.append(ValidationCommand("npm test", "package.json defines a 'test' script"))
        if "lint" in scripts:
            commands.append(ValidationCommand("npm run lint", "package.json defines a 'lint' script"))
        if "typecheck" in scripts:
            commands.append(ValidationCommand("npm run typecheck", "package.json defines a 'typecheck' script"))

    return commands


def _ruff_configured(root: Path) -> bool:
    if (root / "ruff.toml").exists() or (root / ".ruff.toml").exists():
        return True
    return _has_pyproject_section(root, "[tool.ruff]")


def _has_pyproject_section(root: Path, section: str) -> bool:
    pyproject = root / "pyproject.toml"
    if not pyproject.exists():
        return False
    try:
        return section in pyproject.read_text()
    except OSError:
        return False

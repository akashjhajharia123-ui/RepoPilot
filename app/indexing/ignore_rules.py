"""Default ignore rules and .repopilotignore support.

Security note: these rules are a defense-in-depth measure against indexing
secrets, binaries, and generated artifacts. They are NOT a substitute for the
path-safety checks in `safety.py`, which prevent traversal/escape regardless
of ignore rules.
"""
from __future__ import annotations

import fnmatch
from pathlib import Path

DEFAULT_IGNORE_DIRS = {
    ".git", ".venv", "venv", "node_modules", "dist", "build", "target",
    "coverage", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", "egg-info", ".idea", ".vscode", "vendor",
}

DEFAULT_IGNORE_GLOBS = [
    "*.pyc", "*.pyo", "*.so", "*.dll", "*.dylib", "*.exe", "*.bin",
    "*.zip", "*.tar", "*.tar.gz", "*.tgz", "*.7z", "*.rar",
    "*.png", "*.jpg", "*.jpeg", "*.gif", "*.ico", "*.pdf", "*.mp4", "*.mp3",
    "*.lock", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "*.env", ".env", ".env.*", "*.pem", "*.key", "id_rsa*", "*.crt",
    "*credentials*", "*secret*",
]


def load_repopilotignore(root: Path) -> list[str]:
    ignore_file = root / ".repopilotignore"
    if not ignore_file.exists():
        return []
    patterns = []
    for line in ignore_file.read_text(errors="ignore").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            patterns.append(line)
    return patterns


def is_ignored_dir(name: str) -> bool:
    return name in DEFAULT_IGNORE_DIRS or name.endswith(".egg-info")


def is_ignored_file(name: str, extra_patterns: list[str]) -> bool:
    for pattern in DEFAULT_IGNORE_GLOBS + extra_patterns:
        if fnmatch.fnmatch(name, pattern):
            return True
    return False

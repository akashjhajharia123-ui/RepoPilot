from __future__ import annotations

from pathlib import Path

_EXT_LANGUAGE = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".go": "go", ".java": "java",
    ".rb": "ruby", ".rs": "rust", ".c": "c", ".h": "c", ".cpp": "cpp",
    ".hpp": "cpp", ".cs": "csharp", ".php": "php", ".md": "markdown",
    ".rst": "restructuredtext", ".txt": "text", ".json": "json",
    ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".ini": "ini",
    ".cfg": "ini", ".sql": "sql", ".sh": "shell",
}


def detect_language(path: str) -> str:
    return _EXT_LANGUAGE.get(Path(path).suffix.lower(), "unknown")

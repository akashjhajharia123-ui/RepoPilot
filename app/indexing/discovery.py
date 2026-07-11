"""File discovery for the ingestion pipeline.

Walks a snapshot directory, applying ignore rules, size limits, binary
detection, and symlink safety, and yields a `DiscoveredFile` for every
document that should be indexed.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.indexing.ignore_rules import is_ignored_dir, is_ignored_file, load_repopilotignore
from app.indexing.safety import is_within

SOURCE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".java", ".rb", ".rs",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".php", ".md", ".rst", ".txt",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".sql", ".sh",
}


@dataclass
class DiscoveredFile:
    absolute_path: Path
    relative_path: str
    size_bytes: int


def _looks_binary(path: Path, sample_bytes: int = 2048) -> bool:
    try:
        with open(path, "rb") as fh:
            chunk = fh.read(sample_bytes)
    except OSError:
        return True
    if b"\x00" in chunk:
        return True
    try:
        chunk.decode("utf-8")
        return False
    except UnicodeDecodeError:
        return True


def discover_files(snapshot_root: Path) -> list[DiscoveredFile]:
    snapshot_root = snapshot_root.resolve()
    extra_ignores = load_repopilotignore(snapshot_root)
    results: list[DiscoveredFile] = []
    file_count = 0
    total_bytes = 0

    for dirpath, dirnames, filenames in _walk_safely(snapshot_root):
        dirnames[:] = [d for d in dirnames if not is_ignored_dir(d)]
        for filename in filenames:
            if is_ignored_file(filename, extra_ignores):
                continue
            ext = Path(filename).suffix.lower()
            if ext not in SOURCE_EXTENSIONS:
                continue

            abs_path = dirpath / filename
            if abs_path.is_symlink():
                continue  # never follow symlinks during discovery
            if not is_within(snapshot_root, abs_path):
                continue
            try:
                size = abs_path.stat().st_size
            except OSError:
                continue
            if size > settings.max_file_bytes:
                continue
            if _looks_binary(abs_path):
                continue

            file_count += 1
            total_bytes += size
            if file_count > settings.max_file_count:
                break
            if total_bytes > settings.max_repo_bytes:
                break

            results.append(
                DiscoveredFile(
                    absolute_path=abs_path,
                    relative_path=str(abs_path.relative_to(snapshot_root)),
                    size_bytes=size,
                )
            )
    return results


def _walk_safely(root: Path):
    """os.walk wrapper that never follows symlinked directories."""
    import os

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        yield Path(dirpath), dirnames, filenames

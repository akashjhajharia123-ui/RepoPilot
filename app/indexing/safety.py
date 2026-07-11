"""Path-safety utilities.

These functions are the primary defense against path traversal, symlink
escape, and repository-boundary violations during ingestion and patch
application. They must be used at every point where a path derived from
untrusted repository content or an untrusted patch is resolved to disk.
"""
from __future__ import annotations

from pathlib import Path


class PathSafetyError(ValueError):
    """Raised when a path would escape its allowed root or is otherwise unsafe."""


def safe_resolve(root: Path, relative: str) -> Path:
    """Resolve `relative` against `root`, guaranteeing the result stays inside root.

    Rejects: absolute paths, `..` traversal, and symlinks that resolve outside root.
    """
    if relative.startswith("/") or relative.startswith("\\"):
        raise PathSafetyError(f"absolute paths are not allowed: {relative!r}")
    if ".." in Path(relative).parts:
        raise PathSafetyError(f"parent traversal is not allowed: {relative!r}")

    root_resolved = root.resolve()
    candidate = (root_resolved / relative).resolve()

    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise PathSafetyError(f"path escapes root: {relative!r}") from exc

    # If any ancestor component up to root is a symlink pointing outside root,
    # resolve() above already collapsed it into `candidate`, and the relative_to
    # check above catches escape. We additionally reject the leaf being a symlink
    # whose target lies outside root, even if it does not yet exist as a file.
    if candidate.is_symlink():
        target = candidate.resolve()
        try:
            target.relative_to(root_resolved)
        except ValueError as exc:
            raise PathSafetyError(f"symlink escapes root: {relative!r}") from exc

    return candidate


def is_within(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False

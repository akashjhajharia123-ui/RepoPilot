"""Unified diff parsing, validation, and safe application inside a disposable
workspace only. The original repository/snapshot directory is never touched.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from unidiff import PatchSet
from unidiff.errors import UnidiffParseError

from app.core.config import settings
from app.indexing.hashing import content_hash
from app.indexing.safety import PathSafetyError, safe_resolve


class PatchValidationError(ValueError):
    pass


@dataclass
class PatchApplyResult:
    applied: bool
    changed_files: list[str]
    patch_hash: str
    error: str | None = None


def parse_and_validate_diff(diff_text: str) -> PatchSet:
    if not diff_text.strip():
        raise PatchValidationError("empty diff")

    try:
        patch = PatchSet(diff_text)
    except UnidiffParseError as exc:
        raise PatchValidationError(f"could not parse unified diff: {exc}") from exc

    if len(patch) == 0:
        raise PatchValidationError("diff contains no file changes")

    if len(patch) > settings.max_patch_files:
        raise PatchValidationError(
            f"patch touches {len(patch)} files, exceeds MAX_PATCH_FILES={settings.max_patch_files}"
        )

    total_changed_lines = 0
    for pf in patch:
        for hunk in pf:
            total_changed_lines += hunk.added + hunk.removed
        if pf.is_binary_file:
            raise PatchValidationError("binary patches are not allowed")

        for candidate_path in (pf.path, pf.source_file, pf.target_file):
            if candidate_path in (None, "/dev/null"):
                continue
            cleaned = candidate_path.removeprefix("a/").removeprefix("b/")
            if cleaned.startswith("/") or ".." in Path(cleaned).parts:
                raise PatchValidationError(f"unsafe path in patch: {candidate_path!r}")

    if total_changed_lines > settings.max_patch_lines:
        raise PatchValidationError(
            f"patch changes {total_changed_lines} lines, exceeds MAX_PATCH_LINES={settings.max_patch_lines}"
        )

    return patch


def apply_patch_in_workspace(workspace_dir: Path, diff_text: str) -> PatchApplyResult:
    """Applies a validated unified diff to files inside `workspace_dir` only.

    Uses a pure-Python line-based application (no shell `patch`/`git apply`
    call) so that path validation via `safe_resolve` is enforced for every
    touched file before any bytes are written.
    """
    try:
        patch = parse_and_validate_diff(diff_text)
        phash = content_hash(diff_text)
        changed_files: list[str] = []

        for pf in patch:
            rel_path = (pf.path or pf.target_file or pf.source_file).removeprefix("a/").removeprefix("b/")
            try:
                target = safe_resolve(workspace_dir, rel_path)
            except PathSafetyError as exc:
                raise PatchValidationError(str(exc)) from exc

            if pf.is_added_file:
                target.parent.mkdir(parents=True, exist_ok=True)
                new_lines = [line.value for hunk in pf for line in hunk if line.is_added]
                target.write_text("".join(new_lines))
            elif pf.is_removed_file:
                if target.exists():
                    target.unlink()
            else:
                if not target.exists():
                    raise PatchValidationError(f"target file does not exist in workspace: {rel_path}")
                original_lines = target.read_text().splitlines(keepends=True)
                patched_lines = _apply_hunks(original_lines, pf)
                target.write_text("".join(patched_lines))

            changed_files.append(rel_path)

        return PatchApplyResult(applied=True, changed_files=changed_files, patch_hash=phash)
    except PatchValidationError as exc:
        fallback_hash = content_hash(diff_text)
        return PatchApplyResult(applied=False, changed_files=[], patch_hash=fallback_hash, error=str(exc))


def _apply_hunks(original_lines: list[str], patched_file) -> list[str]:
    result = list(original_lines)
    # Apply hunks in reverse order so earlier line-number shifts don't affect
    # not-yet-applied hunks.
    for hunk in sorted(patched_file, key=lambda h: h.source_start, reverse=True):
        start = hunk.source_start - 1
        length = hunk.source_length
        new_block = [line.value for line in hunk if not line.is_removed]
        result[start : start + length] = new_block
    return result

"""Repository ingestion: turns a local path or public git URL into an
immutable snapshot on disk plus a persisted Repository/RepositorySnapshot.

The original repository is NEVER modified: local paths are copied (ignoring
.git and heavy directories) into a per-snapshot directory under
`settings.storage_root/snapshots/<snapshot_id>`, and git URLs are shallow
cloned directly into that same kind of directory.
"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.indexing.ignore_rules import DEFAULT_IGNORE_DIRS
from app.models import Repository, RepositorySnapshot


class IngestionError(Exception):
    pass


def _copy_local_repo(source: Path, dest: Path) -> None:
    def ignore(dir_path: str, names: list[str]) -> set[str]:
        return {n for n in names if n in DEFAULT_IGNORE_DIRS}

    shutil.copytree(source, dest, ignore=ignore, symlinks=False, dirs_exist_ok=True)


def _get_commit_sha(repo_dir: Path) -> str | None:
    git_dir = repo_dir / ".git"
    if not git_dir.exists():
        return None
    try:
        import git

        return git.Repo(repo_dir).head.commit.hexsha
    except Exception:
        return None


def ingest_local_repository(
    db: Session, *, path: str, display_name: str | None = None
) -> tuple[Repository, RepositorySnapshot]:
    source = Path(path).expanduser().resolve()
    if not source.exists() or not source.is_dir():
        raise IngestionError(f"local path does not exist or is not a directory: {source}")

    repository = Repository(
        source_type="local",
        source_uri=str(source),
        display_name=display_name or source.name,
    )
    db.add(repository)
    db.flush()

    snapshot_id = str(uuid.uuid4())
    snapshot_dir = settings.ensure_storage() / "snapshots" / snapshot_id
    snapshot_dir.mkdir(parents=True, exist_ok=True)

    # Determine original commit SHA before copy (source may itself be a git repo)
    commit_sha = _get_commit_sha(source)
    _copy_local_repo(source, snapshot_dir)

    snapshot = RepositorySnapshot(
        id=snapshot_id,
        repository_id=repository.id,
        commit_sha=commit_sha,
        snapshot_path=str(snapshot_dir),
        status="created",
    )
    db.add(snapshot)
    db.commit()
    return repository, snapshot


def ingest_git_url(
    db: Session, *, url: str, display_name: str | None = None, branch: str | None = None
) -> tuple[Repository, RepositorySnapshot]:
    try:
        import git
    except ImportError as exc:  # pragma: no cover - dependency always installed
        raise IngestionError("GitPython is required for URL ingestion") from exc

    repository = Repository(
        source_type="git_url",
        source_uri=url,
        display_name=display_name or url.rsplit("/", 1)[-1].removesuffix(".git"),
        default_branch=branch,
    )
    db.add(repository)
    db.flush()

    snapshot_id = str(uuid.uuid4())
    snapshot_dir = settings.ensure_storage() / "snapshots" / snapshot_id

    try:
        if branch:
            cloned = git.Repo.clone_from(url, snapshot_dir, depth=1, branch=branch)
        else:
            cloned = git.Repo.clone_from(url, snapshot_dir, depth=1)
        commit_sha = cloned.head.commit.hexsha
    except Exception as exc:
        raise IngestionError(f"failed to clone repository: {exc}") from exc

    snapshot = RepositorySnapshot(
        id=snapshot_id,
        repository_id=repository.id,
        commit_sha=commit_sha,
        snapshot_path=str(snapshot_dir),
        status="created",
    )
    db.add(snapshot)
    db.commit()
    return repository, snapshot

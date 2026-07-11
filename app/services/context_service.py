"""Builds issue-aware retrieval queries and bounded file context for the
agent workflow, including simple import-based context expansion."""
from __future__ import annotations

import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import CodeChunk, CodeDocument
from app.retrieval.hybrid import RetrievedChunk, hybrid_retrieve


def build_issue_query(title: str, description: str) -> str:
    stack_frames = re.findall(r"[\w./]+\.py", description)
    identifiers = re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", f"{title} {description}")
    return " ".join([title, description, " ".join(stack_frames), " ".join(identifiers[:20])])


def retrieve_context(db: Session, snapshot_id: str, query: str) -> list[RetrievedChunk]:
    chunks = (
        db.query(CodeChunk)
        .join(CodeDocument)
        .filter(CodeDocument.snapshot_id == snapshot_id)
        .all()
    )
    return hybrid_retrieve(query, chunks, top_k=settings.retrieval_top_k)


def expand_with_imports(db: Session, snapshot_id: str, retrieved: list[RetrievedChunk]) -> list[str]:
    """Bounded expansion: add files imported by already-retrieved Python files,
    matched by module-name substring against indexed document paths."""
    extra_paths: set[str] = set()
    seen_paths = {r.chunk.document.path for r in retrieved if r.chunk.document}
    docs = (
        db.query(CodeDocument)
        .filter(CodeDocument.snapshot_id == snapshot_id, CodeDocument.language == "python")
        .all()
    )
    doc_by_stem = {d.path.rsplit("/", 1)[-1].removesuffix(".py"): d.path for d in docs}

    for item in retrieved:
        chunk = item.chunk
        if not chunk.document or chunk.document.language != "python":
            continue
        for line in chunk.content.splitlines():
            line = line.strip()
            if line.startswith("import ") or line.startswith("from "):
                tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", line)
                for tok in tokens:
                    leaf = tok.split(".")[-1]
                    match = doc_by_stem.get(leaf)
                    if match and match not in seen_paths:
                        extra_paths.add(match)
        if len(extra_paths) >= settings.context_max_files:
            break
    return sorted(extra_paths)[: settings.context_max_files]

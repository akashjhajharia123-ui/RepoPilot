"""Indexing pipeline: discovers files in a snapshot, extracts language,
computes content hashes, chunks content, and persists CodeDocument /
CodeChunk rows. Re-running on an already-indexed snapshot is incremental:
documents whose content hash is unchanged are skipped, changed documents
have their chunks replaced, and removed files have their rows deleted.
"""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.indexing.chunker import chunk_source
from app.indexing.discovery import discover_files
from app.indexing.hashing import content_hash
from app.indexing.language import detect_language
from app.models import CodeChunk, CodeDocument, RepositorySnapshot


def index_snapshot(db: Session, snapshot: RepositorySnapshot) -> RepositorySnapshot:
    root = Path(snapshot.snapshot_path)
    discovered = discover_files(root)

    existing_docs = {
        doc.path: doc
        for doc in db.query(CodeDocument).filter(CodeDocument.snapshot_id == snapshot.id)
    }
    seen_paths: set[str] = set()
    language_counter: Counter[str] = Counter()

    for f in discovered:
        seen_paths.add(f.relative_path)
        language = detect_language(f.relative_path)
        language_counter[language] += 1
        try:
            text = f.absolute_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        chash = content_hash(text)

        existing = existing_docs.get(f.relative_path)
        if existing and existing.content_hash == chash:
            continue  # unchanged: incremental skip

        if existing:
            db.execute(delete(CodeChunk).where(CodeChunk.document_id == existing.id))
            existing.content_hash = chash
            existing.size_bytes = f.size_bytes
            existing.language = language
            document = existing
        else:
            document = CodeDocument(
                snapshot_id=snapshot.id,
                path=f.relative_path,
                language=language,
                content_hash=chash,
                size_bytes=f.size_bytes,
                is_generated=False,
            )
            db.add(document)
            db.flush()

        for chunk in chunk_source(language, text):
            db.add(
                CodeChunk(
                    document_id=document.id,
                    chunk_index=chunk.chunk_index,
                    symbol_name=chunk.symbol_name,
                    symbol_kind=chunk.symbol_kind,
                    start_line=chunk.start_line,
                    end_line=chunk.end_line,
                    content=chunk.content,
                    content_hash=chunk.content_hash,
                    lexical_tokens=_tokenize(chunk.content),
                )
            )

    # remove documents for files no longer present
    removed_paths = set(existing_docs) - seen_paths
    for path in removed_paths:
        doc = existing_docs[path]
        db.execute(delete(CodeChunk).where(CodeChunk.document_id == doc.id))
        db.delete(doc)

    snapshot.file_count = len(discovered)
    snapshot.language_summary = dict(language_counter)
    snapshot.indexed_at = datetime.now(UTC)
    snapshot.status = "indexed"
    db.commit()
    db.refresh(snapshot)
    return snapshot


def _tokenize(text: str) -> list[str]:
    import re

    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text.lower())

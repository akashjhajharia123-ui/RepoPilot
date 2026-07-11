"""Hybrid retrieval: fuses lexical and semantic rankings via reciprocal rank
fusion (RRF), deduplicates overlapping chunks, and enforces a context budget
(max files, max characters) with basic per-file diversity.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.models import CodeChunk
from app.retrieval.lexical import lexical_search
from app.retrieval.semantic import semantic_search

RRF_K = 60


@dataclass
class RetrievedChunk:
    chunk: CodeChunk
    fused_score: float
    lexical_rank: int | None
    semantic_rank: int | None
    reason: str


def hybrid_retrieve(query: str, chunks: list[CodeChunk], top_k: int | None = None) -> list[RetrievedChunk]:
    top_k = top_k or settings.retrieval_top_k
    lexical_hits = lexical_search(query, chunks, top_k=max(top_k * 3, 20))
    semantic_hits = semantic_search(query, chunks, top_k=max(top_k * 3, 20))

    lexical_rank = {h.chunk.id: i for i, h in enumerate(lexical_hits)}
    semantic_rank = {h.chunk.id: i for i, h in enumerate(semantic_hits)}

    by_id = {c.id: c for c in chunks}
    all_ids = set(lexical_rank) | set(semantic_rank)

    fused: list[RetrievedChunk] = []
    for chunk_id in all_ids:
        lr = lexical_rank.get(chunk_id)
        sr = semantic_rank.get(chunk_id)
        score = 0.0
        reasons = []
        if lr is not None:
            score += 1.0 / (RRF_K + lr + 1)
            reasons.append(f"lexical rank {lr + 1}")
        if sr is not None:
            score += 1.0 / (RRF_K + sr + 1)
            reasons.append(f"semantic rank {sr + 1}")
        fused.append(
            RetrievedChunk(
                chunk=by_id[chunk_id],
                fused_score=score,
                lexical_rank=lr,
                semantic_rank=sr,
                reason=" & ".join(reasons),
            )
        )

    fused.sort(key=lambda r: r.fused_score, reverse=True)

    # enforce per-file diversity + context budget
    selected: list[RetrievedChunk] = []
    seen_files: dict[str, int] = {}
    total_chars = 0
    max_per_file = 3
    for item in fused:
        path = item.chunk.document.path if item.chunk.document else "unknown"
        if seen_files.get(path, 0) >= max_per_file:
            continue
        if len(selected) >= settings.context_max_files * max_per_file:
            break
        if total_chars + len(item.chunk.content) > settings.context_max_chars:
            continue
        selected.append(item)
        seen_files[path] = seen_files.get(path, 0) + 1
        total_chars += len(item.chunk.content)
        if len(selected) >= top_k:
            break

    return selected

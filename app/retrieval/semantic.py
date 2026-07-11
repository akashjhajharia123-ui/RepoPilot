"""Semantic retrieval built on the embedding provider abstraction."""
from __future__ import annotations

from dataclasses import dataclass

from app.models import CodeChunk
from app.retrieval.embeddings import cosine_similarity, get_embedding_provider


@dataclass
class SemanticHit:
    chunk: CodeChunk
    score: float


def semantic_search(query: str, chunks: list[CodeChunk], top_k: int = 20) -> list[SemanticHit]:
    if not chunks:
        return []
    provider = get_embedding_provider()
    query_vec = provider.embed(query)
    hits = []
    for chunk in chunks:
        vec = chunk.embedding if chunk.embedding else provider.embed(chunk.content)
        score = cosine_similarity(query_vec, vec)
        hits.append(SemanticHit(chunk=chunk, score=score))
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:top_k]

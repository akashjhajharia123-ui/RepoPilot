"""Embedding provider abstraction for semantic retrieval.

`FakeDeterministicEmbedder` is a hash-based bag-of-words embedding. It is
NOT a production-quality semantic embedding — it captures only lexical
overlap in a fixed-size vector — but it is deterministic, requires no
network access or API key, and lets semantic-retrieval code paths (ranking,
fusion, tests) run in demo mode and CI without a paid provider.

A real provider can be added by implementing `EmbeddingProvider` against a
hosted embeddings API and selecting it via `EMBEDDING_PROVIDER`.
"""
from __future__ import annotations

import hashlib
import math
from typing import Protocol

from app.core.config import settings

VECTOR_DIM = 128


class EmbeddingProvider(Protocol):
    name: str

    def embed(self, text: str) -> list[float]: ...


class FakeDeterministicEmbedder:
    """Deterministic, dependency-free embedding for tests and demo mode."""

    name = "fake-deterministic-v1"

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * VECTOR_DIM
        tokens = text.lower().split()
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % VECTOR_DIM
            vector[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return max(0.0, min(1.0, dot))  # vectors are already unit-normalized


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "fake":
        return FakeDeterministicEmbedder()
    raise NotImplementedError(
        f"Embedding provider '{settings.embedding_provider}' is not configured. "
        "Only 'fake' ships by default; add a real adapter and register it here."
    )

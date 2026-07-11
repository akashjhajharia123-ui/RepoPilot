"""Lexical retrieval using BM25 with path- and symbol-name boosting."""
from __future__ import annotations

import re
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.models import CodeChunk

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


@dataclass
class LexicalHit:
    chunk: CodeChunk
    score: float


def lexical_search(query: str, chunks: list[CodeChunk], top_k: int = 20) -> list[LexicalHit]:
    if not chunks:
        return []
    corpus = [c.lexical_tokens or tokenize(c.content) for c in chunks]
    bm25 = BM25Okapi(corpus)
    query_tokens = tokenize(query)
    scores = bm25.get_scores(query_tokens)

    query_terms = set(query_tokens)
    boosted = []
    for chunk, score in zip(chunks, scores, strict=True):
        boost = 0.0
        path_tokens = set(tokenize(chunk.document.path)) if chunk.document else set()
        if path_tokens & query_terms:
            boost += 0.5
        if chunk.symbol_name and chunk.symbol_name.lower() in query.lower():
            boost += 1.0
        boosted.append(LexicalHit(chunk=chunk, score=float(score) + boost))

    boosted.sort(key=lambda h: h.score, reverse=True)
    return boosted[:top_k]

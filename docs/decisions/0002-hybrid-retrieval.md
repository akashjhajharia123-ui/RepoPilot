# ADR 0002: Hybrid (lexical + semantic) retrieval with reciprocal rank fusion

## Status
Accepted

## Context
Pure lexical (BM25) retrieval misses semantically-related code that doesn't
share vocabulary with the issue text. Pure semantic retrieval is expensive,
requires a real embedding provider to be worth much, and is hard to make
deterministic for tests/CI. Issue reports commonly mix exact identifiers
(function names, stack trace paths) with natural-language descriptions of
symptoms.

## Decision
Run both lexical BM25 (`app/retrieval/lexical.py`) and a pluggable embedding
provider (`app/retrieval/embeddings.py`) and fuse the two rankings with
reciprocal rank fusion (`app/retrieval/hybrid.py`), enforcing a per-file cap
and total character budget so the result is bounded and diverse across
files rather than dominated by one large file.

The default embedding provider (`FakeDeterministicEmbedder`) is an explicitly
labeled, hash-based bag-of-words vector — not a production-quality semantic
embedding — so that the hybrid code path is exercised without a paid API key
in tests and demo mode. `EMBEDDING_PROVIDER` is the extension point for a
real provider.

## Consequences
- Exact-identifier queries (e.g. a function name from a stack trace) are
  reliably found via the lexical path even before/without a real embedder.
- The demo/test hybrid ranking is honest about being lexical-dominated,
  since the fake embedder mostly captures lexical overlap too. Real semantic
  gains only materialize once a real embedding provider is configured.
- RRF was chosen over weighted score averaging because BM25 and cosine
  similarity live on different, provider-dependent scales; rank fusion
  avoids having to calibrate a magic blending weight.

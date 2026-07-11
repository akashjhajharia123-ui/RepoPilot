"""Chunking pipeline.

Python files are chunked symbol-aware using `python_symbols`. All other
languages fall back to fixed-size line-window chunking with overlap, which is
a documented, honest fallback rather than a fake "universal parser".
"""
from __future__ import annotations

from dataclasses import dataclass

from app.indexing.hashing import content_hash
from app.indexing.python_symbols import extract_python_symbols

FALLBACK_WINDOW_LINES = 60
FALLBACK_OVERLAP_LINES = 10


@dataclass
class Chunk:
    chunk_index: int
    symbol_name: str | None
    symbol_kind: str | None
    start_line: int
    end_line: int
    content: str
    content_hash: str


def chunk_python(source: str) -> list[Chunk]:
    lines = source.splitlines()
    analysis = extract_python_symbols(source)

    if analysis.parse_error or not analysis.symbols:
        return _chunk_fallback(source)

    chunks: list[Chunk] = []
    # Only keep top-level-ish symbols to avoid heavily nested duplication:
    # a symbol is kept if no other symbol strictly contains it with a smaller span gap.
    top_level = _select_non_overlapping(analysis.symbols)
    covered: set[int] = set()
    for idx, sym in enumerate(top_level):
        text = "\n".join(lines[sym.start_line - 1 : sym.end_line])
        chunks.append(
            Chunk(
                chunk_index=idx,
                symbol_name=sym.name,
                symbol_kind=sym.kind,
                start_line=sym.start_line,
                end_line=sym.end_line,
                content=text,
                content_hash=content_hash(text),
            )
        )
        covered.update(range(sym.start_line, sym.end_line + 1))

    # capture module-level code not covered by any symbol (imports, constants)
    uncovered_lines = [i for i in range(1, len(lines) + 1) if i not in covered]
    if uncovered_lines:
        text = "\n".join(lines[i - 1] for i in uncovered_lines)
        if text.strip():
            chunks.append(
                Chunk(
                    chunk_index=len(chunks),
                    symbol_name=None,
                    symbol_kind="module_level",
                    start_line=min(uncovered_lines),
                    end_line=max(uncovered_lines),
                    content=text,
                    content_hash=content_hash(text),
                )
            )
    return chunks


def _select_non_overlapping(symbols):
    # Keep the outermost symbols only (drop methods nested inside already-covered classes)
    symbols_sorted = sorted(symbols, key=lambda s: (s.start_line, -(s.end_line)))
    selected = []
    last_end = -1
    for sym in symbols_sorted:
        if sym.start_line > last_end:
            selected.append(sym)
            last_end = sym.end_line
    return selected


def _chunk_fallback(source: str) -> list[Chunk]:
    lines = source.splitlines()
    if not lines:
        return []
    chunks: list[Chunk] = []
    idx = 0
    start = 0
    step = FALLBACK_WINDOW_LINES - FALLBACK_OVERLAP_LINES
    while start < len(lines):
        end = min(start + FALLBACK_WINDOW_LINES, len(lines))
        text = "\n".join(lines[start:end])
        chunks.append(
            Chunk(
                chunk_index=idx,
                symbol_name=None,
                symbol_kind="window",
                start_line=start + 1,
                end_line=end,
                content=text,
                content_hash=content_hash(text),
            )
        )
        idx += 1
        if end == len(lines):
            break
        start += step
    return chunks


def chunk_source(language: str, source: str) -> list[Chunk]:
    if language == "python":
        return chunk_python(source)
    return _chunk_fallback(source)

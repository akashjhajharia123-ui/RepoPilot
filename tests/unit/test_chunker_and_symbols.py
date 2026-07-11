from app.indexing.chunker import chunk_source
from app.indexing.hashing import content_hash
from app.indexing.python_symbols import extract_python_symbols

SOURCE = '''import os


def foo(x):
    return x + 1


class Bar:
    def method(self):
        return 1


async def baz():
    return 2
'''


def test_extract_python_symbols_finds_all_kinds():
    analysis = extract_python_symbols(SOURCE)
    kinds = {s.kind for s in analysis.symbols}
    names = {s.name for s in analysis.symbols}
    assert "function" in kinds
    assert "class" in kinds
    assert "async_function" in kinds
    assert {"foo", "Bar", "baz"} <= names
    assert "os" in analysis.imports


def test_extract_python_symbols_handles_syntax_error():
    analysis = extract_python_symbols("def broken(:\n")
    assert analysis.parse_error is not None
    assert analysis.symbols == []


def test_chunk_python_preserves_line_ranges_and_traceability():
    chunks = chunk_source("python", SOURCE)
    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.start_line >= 1
        assert chunk.end_line >= chunk.start_line
        assert chunk.content_hash == content_hash(chunk.content)
    names = {c.symbol_name for c in chunks}
    assert "foo" in names


def test_chunk_fallback_for_unsupported_language():
    text = "\n".join(f"line {i}" for i in range(150))
    chunks = chunk_source("go", text)
    assert len(chunks) > 1  # windowed with overlap
    assert chunks[0].symbol_kind == "window"

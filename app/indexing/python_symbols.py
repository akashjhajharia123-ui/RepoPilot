"""Python-specific symbol extraction using the stdlib `ast` module.

Extracts top-level and nested functions/classes (including async functions)
with accurate 1-indexed line ranges, plus module-level imports for later
context-expansion.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass


@dataclass
class Symbol:
    name: str
    kind: str  # function | async_function | class | method
    start_line: int
    end_line: int


@dataclass
class PythonAnalysis:
    symbols: list[Symbol]
    imports: list[str]
    parse_error: str | None = None


def extract_python_symbols(source: str) -> PythonAnalysis:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return PythonAnalysis(symbols=[], imports=[], parse_error=str(exc))

    symbols: list[Symbol] = []
    imports: list[str] = []

    def end_line_of(node: ast.stmt) -> int:
        return node.end_lineno if node.end_lineno is not None else node.lineno

    class Visitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            symbols.append(Symbol(node.name, "function", node.lineno, end_line_of(node)))
            self.generic_visit(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            symbols.append(Symbol(node.name, "async_function", node.lineno, end_line_of(node)))
            self.generic_visit(node)

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            symbols.append(Symbol(node.name, "class", node.lineno, end_line_of(node)))
            self.generic_visit(node)

        def visit_Import(self, node: ast.Import) -> None:
            for alias in node.names:
                imports.append(alias.name)

        def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
            module = node.module or ""
            for alias in node.names:
                imports.append(f"{module}.{alias.name}" if module else alias.name)

    Visitor().visit(tree)
    symbols.sort(key=lambda s: s.start_line)
    return PythonAnalysis(symbols=symbols, imports=sorted(set(imports)))

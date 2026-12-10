"""Which paths a review delta changed that count as code or tests (ADR-CORE-004 A7). Pure.

A document is a path under docs/ or a path whose suffix names a document (md, html, txt, json). Every other changed path is code
or a test: a delta that touches one reopens every diff-scoped question, and a delta of documents alone reopens none.

A production file is any changed path with no folder named tests or docs among its folders, at any depth: the rows that ask about
production code (applies = "production") are asked when a delta touches one, and not when it touches tests or documents alone.
"""

from __future__ import annotations


_DOCUMENT_SUFFIXES = (".md", ".html", ".txt", ".json")
_NON_PRODUCTION_FOLDERS = frozenset(("tests", "docs"))


def is_document(path: str) -> bool:
    return path.startswith("docs/") or path.endswith(_DOCUMENT_SUFFIXES)


def touches_code_or_tests(changed: frozenset[str]) -> bool:
    return any(not is_document(path) for path in changed)


def is_production(path: str) -> bool:
    return _NON_PRODUCTION_FOLDERS.isdisjoint(path.split("/")[:-1])


def touches_production(changed: frozenset[str]) -> bool:
    return any(is_production(path) for path in changed)

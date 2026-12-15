"""The edge categories every interface is crossed with, unless the workflow names its own."""

from __future__ import annotations


DEFAULT_EDGE_CATEGORIES: tuple[str, ...] = (
    "empty",
    "unknown",
    "malformed",
    "dependency-gone",
    "repeated",
    "concurrent",
    "crash",
)

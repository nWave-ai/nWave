"""One name on a declared path, as Windows reports it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ComponentFact:
    """One name on a declared path, as Windows reports it: a reparse point, a directory, a regular file."""

    is_reparse: bool
    is_directory: bool
    is_regular: bool

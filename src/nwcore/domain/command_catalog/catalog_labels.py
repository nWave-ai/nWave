"""The names a host gives its command catalog: the program that prints it, and where its catalog file lives.

The reader and its adapter print these names in refusals, so the core names no tool itself.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogLabels:
    program: str
    file_name: str
    file_path: str

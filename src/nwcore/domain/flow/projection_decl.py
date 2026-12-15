"""One [[projection]] row of a flow pack: a document built from one record, its label, its format and the ordered sections it holds.

The sections are the [[section]] rows that name this projection. The path is optional: a document whose location a
configuration names declares none, and the composition root resolves it.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProjectionDecl:
    id: str
    record: str
    path: str | None
    label: str
    format: str

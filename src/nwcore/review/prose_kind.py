"""The kinds of change the decision proves to be form and not behaviour. The value is the word the review log writes."""

from __future__ import annotations

from enum import StrEnum


class ProseKind(StrEnum):
    BRIEF = "brief"
    DOCUMENT = "document"
    PYTHON = "python-comments-and-docstrings"

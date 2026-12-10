"""The kind a template parameter tag declares: TEXT for a short text in one line, FILE for a reference to an existing file.

The kind is the one place a parameter's contract is named: its word in the help, and the placeholder the usage, the example,
the corrected HOW and the entry prompt all show. A field of a tag carries its kind, so no reader keeps a second copy.
"""

from __future__ import annotations

from enum import Enum


class ParameterKind(Enum):
    TEXT = "text"
    FILE = "file"

    @property
    def placeholder(self) -> str:
        """The text that stands for the value the person must give: a text, or the path of an existing file."""
        match self:
            case ParameterKind.TEXT:
                return "<text of at least 1 characters>"
            case ParameterKind.FILE:
                return "<path of an existing file>"

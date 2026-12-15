"""The explicit kind of a parameter that no template tag declares.

A parameter holds either the kind its tag declares or this value. It is never None: a parameter built without an answer is refused
when its tag is read (Parameter.tag), instead of rendering as text.
"""

from __future__ import annotations

from enum import Enum


class Untagged(Enum):
    """The kind of a parameter that no template tag declares: its field is a legacy field, and it has no kind of its own."""

    UNTAGGED = "untagged"


UNTAGGED = Untagged.UNTAGGED

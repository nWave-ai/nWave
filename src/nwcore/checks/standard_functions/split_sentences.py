"""The split_sentences standard function: the number of sentences a text splits into at terminal punctuation followed by
white space. The result is a count, so a numeric kind can compare it."""

from __future__ import annotations

import re


_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text: str) -> int:
    return sum(1 for piece in _BOUNDARY.split(text.strip()) if piece.strip())

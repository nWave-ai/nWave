"""The count_equal standard function: the number of lines of a text that equal a value exactly."""

from __future__ import annotations


def count_equal(text: str, value: str) -> int:
    return text.splitlines().count(value)

"""The count standard function: the non-overlapping occurrences of a token in a text. An empty token has no defined count."""

from __future__ import annotations

from nwcore.checks.finding import Finding


def count(text: str, token: str) -> int | Finding:
    if token == "":
        return Finding("standard_function", "count", "empty token")
    return text.count(token)

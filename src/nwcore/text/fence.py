"""Fences for text: a block whose fence is longer than every backtick run inside it, and a diff block."""

from __future__ import annotations

import re

from nwcore.text.fence_reference import FactReference
from nwcore.text.normalize import normalize


def _fence_marker(content):
    return (
        "`" * (1 + max(len(match[0]) for match in re.finditer(r"`+", content)))
        if "```" in content
        else "```"
    )


def fenced_exact(text: str, *, language="text") -> str:
    fence = _fence_marker(text)
    return f"{fence}{language}\n{text}\n{fence}\n"


def fenced(text: str | FactReference, *, language="text") -> str:
    """Fence free text using the canonical TEXT line-end rule."""
    if isinstance(text, FactReference):
        return text.marker + text.identity + text.marker + "\n"
    return fenced_exact(normalize(text), language=language)


def fenced_diff(text: str) -> str:
    """Retain supplied diff bytes apart from the required final line feed."""
    content = text if text.endswith("\n") else text + "\n"
    fence = _fence_marker(content)
    return f"{fence}diff\n{content}{fence}\n"

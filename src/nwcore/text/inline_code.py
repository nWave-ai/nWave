"""Inline code quoting: a value is written bare when it is a plain name, else between backtick runs longer than its own."""

from __future__ import annotations

import re


def inline(text: str) -> str:
    if text.isalnum() or re.fullmatch(r"[A-Za-z0-9/.][A-Za-z0-9_./:-]*", text):
        return text
    marker = "`" * (
        1 + max((len(run[0]) for run in re.finditer(r"`+", text)), default=0)
    )
    padding = (
        " "
        if text.strip(" ")
        and (text.startswith(("`", " ")) or text.endswith(("`", " ")))
        else ""
    )
    return marker + padding + text + padding + marker

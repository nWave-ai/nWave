"""Parses the from column of a question row: `list` (the row belongs to its list), `producer:<recipe>` (the row states an
obligation the producer template of that recipe gives) or `skill:<name>`. Anything else is refused by the reader."""

from __future__ import annotations

import re


_PRODUCER = re.compile(r"producer:[a-z][a-z0-9.\-]*")
_SKILL = re.compile(r"skill:[a-z][a-z0-9\-]*")


def parse_question_source(raw: str) -> str:
    if raw == "list" or _PRODUCER.fullmatch(raw) or _SKILL.fullmatch(raw):
        return raw
    raise ValueError(raw)

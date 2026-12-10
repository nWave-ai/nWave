"""A commit identity: the full hexadecimal object name of a commit, 40 digits (SHA-1) or 64 (SHA-256)."""

from __future__ import annotations

import re

from nwcore.domain.arguments.checks import exact_text, refused_by_value


@refused_by_value
def commit_valid(value: str) -> bool:
    text = exact_text(value, "commit_valid", "value")
    return re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", text) is not None

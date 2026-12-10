"""The shape of a locator an answer cites: PATH:LINE (a repository path and a positive line), or a single id such as a promise,
scenario or ADR row. A locator with a blank, a space or a colon outside the PATH:LINE form is malformed."""

from __future__ import annotations

import re


_PATH_LINE = re.compile(r"[A-Za-z0-9_./\-]+:[1-9][0-9]*")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_.\-]*")


def locator_is_well_formed(text: str | None) -> bool:
    if not text:
        return False
    return _PATH_LINE.fullmatch(text) is not None or _ID.fullmatch(text) is not None


def locator_path(text: str | None) -> str | None:
    """The repository path a PATH:LINE locator names; None when the text names no path (an id, a blank or a malformed locator)."""
    if text is None or _PATH_LINE.fullmatch(text) is None:
        return None
    return text.rsplit(":", 1)[0]

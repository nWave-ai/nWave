"""Glob patterns over relative paths: '*' stays within one path segment, '**' crosses segments, and '/**/' admits zero or
more directories.

A pattern is matched against a lexically normalised path. An absolute path, an empty path or a path that does not
normalise to a relative one matches no pattern. Pure: no filesystem is read.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from functools import cache


@dataclass(frozen=True)
class GlobPattern:
    """One path or glob, relative to the root a caller matches from."""

    text: str

    def matches(self, path: str) -> bool:
        return _compiled(self.text).fullmatch(path) is not None


@cache
def _compiled(text: str) -> re.Pattern[str]:
    return re.compile(_glob_regex(text))


def _glob_regex(text: str) -> str:
    parts = []
    index = 0
    while index < len(text):
        if text.startswith("/**/", index):
            parts.append("/(?:.*/)?")
            index += 4
        elif text.startswith("**", index):
            parts.append(".*")
            index += 2
        else:
            parts.append(_glob_character(text[index]))
            index += 1
    return "".join(parts)


def _glob_character(character: str) -> str:
    if character == "*":
        return "[^/]*"
    if character == "?":
        return "[^/]"
    return re.escape(character)


def _normal(path):
    if not isinstance(path, str) or not path or path.startswith("/"):
        return None
    return posixpath.normpath(path)


def matches_any(path, patterns) -> bool:
    """True when the lexically normalised path stays a relative path that one of the patterns matches.

    Absolute paths, paths that escape their root and other casings of a suffix match nothing.
    """
    normal = _normal(path)
    return normal is not None and any(pattern.matches(normal) for pattern in patterns)

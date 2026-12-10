"""Whether a repository path (forward slashes, relative to the root) falls under a declared pattern.

A pattern ending in a slash is a folder: it covers every path below it. Any other pattern is read segment by segment: a
segment may use the wildcards of fnmatch (`*`, `?`, `[...]`) and never matches across a slash, and a segment `**` stands for
any number of folders, none included. Matching is exact in case. A pattern is data the project declares; this function
decides nothing about which patterns are sensible.
"""

from __future__ import annotations

from fnmatch import fnmatchcase


ANY_DEPTH = "**"


def covers(pattern: str, path: str) -> bool:
    """True when path is the file or below the folder the pattern names."""
    if pattern.endswith("/"):
        return path.startswith(pattern)
    return _segments_match(tuple(pattern.split("/")), tuple(path.split("/")))


def _segments_match(pattern: tuple[str, ...], path: tuple[str, ...]) -> bool:
    if not pattern:
        return not path
    head, rest = pattern[0], pattern[1:]
    if head == ANY_DEPTH:
        return any(
            _segments_match(rest, path[skipped:]) for skipped in range(len(path) + 1)
        )
    return bool(path) and fnmatchcase(path[0], head) and _segments_match(rest, path[1:])

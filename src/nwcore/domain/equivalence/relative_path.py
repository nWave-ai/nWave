"""The rule every path of a case's input tree obeys: relative, POSIX-separated, and inside the case's temporary root."""

from __future__ import annotations


def relative_path_problem(path: str) -> str | None:
    if not path:
        return "the path is empty"
    if path.startswith("/") or "\\" in path or "\x00" in path:
        return "the path is absolute, or holds a backslash or a NUL character"
    if any(part in ("", ".", "..") for part in path.split("/")):
        return "the path has an empty, '.' or '..' part"
    return None

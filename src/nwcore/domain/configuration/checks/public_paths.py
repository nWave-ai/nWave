"""The check of examine.public: the non-empty list of relative paths or globs the examiner reads beyond its defaults."""

import re
import sys

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


def declared_path_problem(path):
    """Why a declared path is not admitted, or None. The rule follows the host's path semantics. On POSIX
    only '/' separates segments and only a leading '/' is absolute, so a backslash, a colon or a drive-like
    prefix is an ordinary in-root name and is admitted. On Windows '\\' also separates segments, a leading
    backslash is UNC or device, and a leading drive letter and colon is refused. On every host, refused: an
    empty path; a path no UTF-8 file name can carry (an unpaired surrogate); a leading separator (absolute);
    a NUL or control character; and a segment that is empty, '.' or '..'."""
    if path == "":
        return "is empty, so it names no file"
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        return "is not valid UTF-8 text: it holds an unpaired surrogate, so no file name can carry it"
    windows = sys.platform == "win32"
    separators = "/\\" if windows else "/"
    if path.startswith(tuple(separators)):
        return (
            "starts with a slash or a backslash, so it is absolute, a UNC or a device path"
            if windows
            else "starts with a slash, so it is absolute"
        )
    if windows and re.match(r"[A-Za-z]:", path):
        return (
            "starts with a drive letter and a colon, so it names a drive-relative file"
        )
    if any(ord(character) < 32 or ord(character) == 127 for character in path):
        return "contains a NUL or control character"
    if any(
        segment in ("", ".", "..")
        for segment in re.split(f"[{re.escape(separators)}]", path)
    ):
        return "has an empty, '.' or '..' segment, which can leave the candidate"
    return None


def _public_problem(entry):
    """Why one declared public pattern is not admitted, or None when it is a plain relative pattern."""
    if not isinstance(entry, str):
        return f"entry {entry!r} is not a string"
    problem = declared_path_problem(entry)
    if problem is not None:
        return f"entry {entry!r} {problem}"
    return None


def public_paths(value: object, _limit: object = None):
    if not isinstance(value, list) or not value:
        return refuse(
            "ConfigurationMalformed",
            "examine.public must be a non-empty JSON array of relative paths or globs",
            'Write examine.public as a JSON array of relative paths or globs, such as ["README.md"].',
        )
    problem = next(
        (found for found in map(_public_problem, value) if found is not None), None
    )
    if problem is not None:
        return refuse(
            "ConfigurationMalformed",
            "examine.public "
            + problem
            + ": a declared pattern is relative to the candidate and names no "
            "absolute, parent or empty segment",
            'Write examine.public as relative paths or globs, such as ["docs/runbooks/**.md"].',
        )
    return Built(tuple(dict.fromkeys(value)))

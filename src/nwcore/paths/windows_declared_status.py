"""The status of a declared path on Windows, decided from its facts alone."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.paths.windows_facts import WindowsFacts

OK = "ok"
MISSING = "missing"
NOT_DIRECTORY = "not_directory"
REPARSE_POINT = "reparse_point"
WINDOWS_NOT_PROGRAM = "windows_not_program"


def windows_declared_status(facts: WindowsFacts) -> str:
    """The status of a declared path on Windows, decided from its facts alone: a reparse point refuses first."""
    if (
        any(directory.is_reparse for directory in facts.directories)
        or facts.final.is_reparse
    ):
        return REPARSE_POINT
    if not all(directory.is_directory for directory in facts.directories):
        return NOT_DIRECTORY
    if not facts.final.is_regular:
        return MISSING
    if not facts.final_is_program:
        return WINDOWS_NOT_PROGRAM
    return OK

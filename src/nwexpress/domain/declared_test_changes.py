"""The test changes one request declares, and the rule that lists the test changes a candidate makes outside them.

A request without the section declares nothing, so every test change of its candidate is outside the declaration. A test
path is a changed path with a folder named tests among its folders; a path matched by a declared glob is inside it.
"""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import TYPE_CHECKING

from nwexpress.domain.declared_test_change import DeclaredTestChange
from nwexpress.domain.request_document import RequestDocument


if TYPE_CHECKING:
    from collections.abc import Iterable


SECTION = "## Declared test changes"

TEST_FOLDER = "tests"


@dataclass(frozen=True)
class DeclaredTestChanges:
    entries: tuple[DeclaredTestChange, ...]

    @classmethod
    def of(cls, request_text: str) -> DeclaredTestChanges:
        """The changes the request's section declares; a line that does not parse declares nothing."""
        parsed = (
            DeclaredTestChange.parse(line) for line in cls._section_lines(request_text)
        )
        return cls(tuple(entry for entry in parsed if entry is not None))

    @classmethod
    def invalid_lines(cls, section_text: str) -> tuple[str, ...]:
        """The non-blank lines of a section the request verb was given that do not state a glob, a kind and a reason."""
        return tuple(
            line.strip()
            for line in section_text.splitlines()
            if line.strip() and DeclaredTestChange.parse(line) is None
        )

    @staticmethod
    def test_paths(changed: Iterable[str]) -> tuple[str, ...]:
        """The changed paths that are test files, in their order."""
        return tuple(path for path in changed if TEST_FOLDER in path.split("/")[:-1])

    def outside(self, paths: tuple[str, ...]) -> tuple[str, ...]:
        """The paths no declared glob matches, in their order."""
        return tuple(
            path
            for path in paths
            if not any(fnmatchcase(path, entry.glob) for entry in self.entries)
        )

    @staticmethod
    def _section_lines(request_text: str) -> tuple[str, ...]:
        return RequestDocument.section(request_text, SECTION)

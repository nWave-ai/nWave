"""The size of a change in production lines, test lines and files, counted from the per-file line counts git reports.

Pure: the counts are given and the rule that sorts each file is here. A line is an added or a deleted line of its file
(git's numstat churn). A binary file has no line count and adds no line, but it is still a file. A file under a folder
named docs adds to the file total only. A file under a folder named tests, at any depth, adds its lines to the test lines;
every other file adds its lines to the production lines.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

TESTS_FOLDER = "tests"
DOCS_FOLDER = "docs"


@dataclass(frozen=True)
class ChangeSize:
    production_lines: int
    test_lines: int
    files: int

    @classmethod
    def of(cls, counts: Mapping[str, tuple[int | None, int | None]]) -> ChangeSize:
        """The size of the change given each changed path with its added and deleted lines (None for a binary file)."""
        production = 0
        tests = 0
        for path, (added, deleted) in counts.items():
            lines = (added or 0) + (deleted or 0)
            folders = path.split("/")[:-1]
            if TESTS_FOLDER in folders:
                tests += lines
            elif DOCS_FOLDER not in folders:
                production += lines
        return cls(production_lines=production, test_lines=tests, files=len(counts))

    def line(self) -> str:
        return f"size: {self.production_lines} production lines, {self.test_lines} test lines, {self.files} files"

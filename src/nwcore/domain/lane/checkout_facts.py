"""The five checkout facts one grouped git call answers, read from the lines git prints for it.

git prints one line per question, in the order the questions are asked, so one call answers all five: the top level, the
git directory, the common git directory as git prints it relative to the directory it ran in, the private folder, and the
common git directory as an absolute path. The value holds those text lines; it names no path and starts no process. Any
other number of lines is not a grouped answer, and the caller then asks each question on its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self

from nwcore.domain.arguments.checks import exact_texts, refused_by_value


FACT_COUNT = 5


@dataclass(frozen=True)
class CheckoutFacts:
    top: str
    git_dir: str
    common_relative: str
    private: str
    common_absolute: str

    @classmethod
    @refused_by_value
    def parse(cls, lines: list[str]) -> Self | None:
        """The facts of the lines one grouped call printed, in the order its questions were asked; None when the call did
        not print exactly one line per question. A hostile argument is answered by an ArgumentRefused, never read as text."""
        texts = exact_texts(lines, list, "CheckoutFacts.parse", "lines")
        if len(texts) != FACT_COUNT:
            return None
        top, git_dir, common_relative, private, common_absolute = texts
        return cls(top, git_dir, common_relative, private, common_absolute)

"""What the host found when it looked for the program a suite starts: found, missing, or not a file it can start."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ProgramLookup:
    """The result of looking for the first word of a suite's argv, without starting anything."""

    word: str
    status: str
    path: str

    FOUND = "found"
    MISSING = "missing"
    NOT_EXECUTABLE = "not_executable"
    NOT_A_FILE = "not_a_file"
    ESCAPES_ROOT = "escapes_root"

    @property
    def starts(self) -> bool:
        return self.status == self.FOUND

    @staticmethod
    def is_path(word: str) -> bool:
        """A word with a separator names a file by its path from the repository root; a bare word names a program on PATH."""
        return "/" in word or "\\" in word

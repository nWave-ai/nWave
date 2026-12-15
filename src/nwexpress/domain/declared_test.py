"""One entry of the equivalence record's chosen_test_files: the file that holds a chosen test, and optionally the replacement the
author names for it, written 'TEST_ID = PATH' or 'TEST_ID = PATH => REPLACEMENT_ID'.

The parse is pure: it splits the entry and refuses an entry that is not one of those shapes. Whether the file exists, holds the
test and mentions its name, and whether the replacement is a test the head holds, is decided by the verifier, which reads git.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeclaredTest:
    test: str
    path: str
    replacement: str | None = None

    @classmethod
    def parse(cls, entry: str) -> DeclaredTest:
        """The test id, the path and the named replacement of one entry; a ValueError names why the entry is not one."""
        declaration, arrow, replacement = entry.partition("=>")
        test, separator, path = declaration.partition("=")
        if not separator or not test.strip() or not path.strip():
            raise ValueError(
                f"'{entry}' is not 'TEST_ID = PATH' or 'TEST_ID = PATH => REPLACEMENT_ID'"
            )
        if arrow and not replacement.strip():
            raise ValueError(f"'{entry}' names no replacement after '=>'")
        return cls(test.strip(), path.strip(), replacement.strip() if arrow else None)

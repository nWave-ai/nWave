"""The journal's content is not the content the record was decided on: the append is refused and nothing is written.

It is raised by a journal writer (the default writer, or any adapter that honours the append's digest) before any write, and
handed to the engine as the refusal of the record or the replay step. expected and found are digests (short forms)."""

from __future__ import annotations


class JournalChanged(Exception):
    def __init__(self, path: str, expected: str, found: str) -> None:
        super().__init__(
            f"the journal '{path}' changed: expected digest {expected}, found {found}"
        )
        self.path = path
        self.expected = expected
        self.found = found

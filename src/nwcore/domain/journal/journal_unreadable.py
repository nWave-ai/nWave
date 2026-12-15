"""The journal could not be read through the caller's read operation, or its content is not records. It is raised by the session
and handed to the engine as the refusal of the record or the replay: no record is appended after it."""

from __future__ import annotations


class JournalUnreadable(Exception):
    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"the journal '{path}' cannot be read: {reason}")
        self.path = path
        self.reason = reason

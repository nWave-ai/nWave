"""A journal append failed with an operating-system error. The line is not left in the journal: it is removed again when the write
started and failed, and the refusal says whether that removal succeeded. Raised by the default writer before the write when the
failure comes first; the engine returns it as the refusal of the record or the replay step (nothing more is appended)."""

from __future__ import annotations


class JournalNotWritten(Exception):
    def __init__(self, path: str, reason: str) -> None:
        self.path = path
        self.reason = reason
        self.what = f"the journal '{path}' cannot be written: {reason}"
        self.why = (
            "a record is appended only after the journal is checked to hold the content the record was decided on, and a line that "
            "cannot be written in full and synced is removed again; no other record is written after this refusal"
        )
        self.how = (
            "give the process write access to the journal and to the folder that holds it; if the message says the journal may end "
            "with a partial line, delete that partial line and keep every line before it; then run the command again"
        )
        super().__init__(self.what)

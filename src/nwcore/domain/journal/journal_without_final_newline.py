"""Raised by an append to a journal whose last byte is not a newline; it carries the WHAT, WHY and HOW of the refusal."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


class JournalWithoutFinalNewline(ValueError):
    def __init__(self, path: Path) -> None:
        self.path = path
        self.what = f"the journal ends without a final newline: {path}"
        self.why = "a new record would be glued to the old last line, and the journal could not be read again"
        self.how = (
            "if the last line is a complete record, append one LF byte to the end of the file; if the last line is "
            "cut short, delete that partial line and keep every line before it; then run the command again"
        )
        super().__init__(f"WHAT: {self.what}\nWHY: {self.why}\nHOW: {self.how}")

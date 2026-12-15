"""An answer to a pause, as the view reads it: the only thing the view needs is the sequence number of the record it answers.

The answer store and its file format stay in nwexpress; the caller passes the answers in as values.
"""

from __future__ import annotations

from typing import Protocol


class PauseAnswer(Protocol):
    @property
    def after_seq(self) -> int: ...

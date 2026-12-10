"""ReleaseView: where one integrated card sits in the release view."""

from __future__ import annotations

from enum import StrEnum


class ReleaseView(StrEnum):
    """The four places a card can sit. The value is the word the board JSON carries."""

    CANDIDATE = "candidate"
    DONE = "done"
    HISTORY = "history"
    COULD_NOT_VERIFY = "could_not_verify"

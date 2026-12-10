"""The decision on an answer to the awaited pause: nothing awaits it, no author, empty text, or accepted.

Pure: the awaited flag, the author and the text are values; the journal lock, the answer store and the words a person
reads stay in the nwexpress wrapper. Only the flag True awaits a pause, and an author or text that is not non-blank text
names no one and answers nothing, so the decision returns for any value. The ladder order is fixed: awaited first, then
the author, then the text.
"""

from __future__ import annotations

from enum import StrEnum


class AnswerKind(StrEnum):
    NOTHING_AWAITED = "nothing-awaited"
    NO_AUTHOR = "no-author"
    EMPTY_TEXT = "empty-text"
    ACCEPTED = "accepted"

    @classmethod
    def decide(cls, awaited: object, author: object, text: object) -> AnswerKind:
        if awaited is not True:
            return cls.NOTHING_AWAITED
        if not (isinstance(author, str) and author.strip()):
            return cls.NO_AUTHOR
        if not (isinstance(text, str) and text.strip()):
            return cls.EMPTY_TEXT
        return cls.ACCEPTED

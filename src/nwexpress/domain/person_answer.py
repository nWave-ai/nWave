"""The reply of one person to one pause: the text as given and the id of the person who gave it. An answer answers exactly
the pause after one journal record. The pause is the nwcore handoff view's, and the decision on the reply is nwcore's;
this type keeps the words a person reads and the stored answer."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.handoff.answer_kind import AnswerKind
    from nwcore.handoff.pause import Pause


class PersonAnswer:
    """The reply of one person to one pause: the text as given and the id of the person who gave it."""

    def __init__(
        self,
        after_seq: int,
        after_step: str,
        question: str,
        author: str,
        text: str,
    ) -> None:
        self.after_seq = after_seq
        self.after_step = after_step
        self.question = question
        self.author = author
        self.text = text

    @classmethod
    def from_decision(
        cls, kind: AnswerKind, pause: Pause | None, author: str, text: str
    ) -> PersonAnswer:
        """The answer the recorder keeps for the kind the engine decided: a refusal with its words for a blank author or
        text, and otherwise the answer to the pause with the author and the text stripped."""
        from nwcore.handoff.answer_kind import AnswerKind

        if kind is AnswerKind.NO_AUTHOR:
            raise Refusal(
                refusal_id=RefusalId.MISSING_FACT,
                what="the answer names no author",
                why="an answer keeps the id of the person who gave it, so the record says who decided",
                how="give --author with the id of the person who answers",
            )
        if kind is AnswerKind.EMPTY_TEXT:
            raise Refusal(
                refusal_id=RefusalId.MISSING_FACT,
                what="the answer text is empty",
                why="an answer keeps the words the person gave; an empty answer decides nothing",
                how="give --text with the words of the answer",
            )
        if pause is None:
            raise TypeError("an accepted answer needs the pause it answers")
        return cls(
            pause.after_seq,
            pause.after_step,
            pause.question,
            author.strip(),
            text.strip(),
        )

    def answers(self, pause: Pause) -> bool:
        return self.after_seq == pause.after_seq

    def to_dict(self) -> dict[str, Any]:
        return {
            "after_seq": self.after_seq,
            "after_step": self.after_step,
            "question": self.question,
            "author": self.author,
            "text": self.text,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PersonAnswer:
        return cls(
            int(data["after_seq"]),
            str(data["after_step"]),
            str(data["question"]),
            str(data["author"]),
            str(data["text"]),
        )

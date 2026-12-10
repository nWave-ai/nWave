"""The decision of `nwexpress sentences`: the numbered sentences of a request's text, which must hold at least one sentence.

The text comes in as a value: the adapter reads the file, and the adapter prints the sentences. `next --request` reads the same
file through the same adapter and check, so a file that holds no sentence is refused in one place with WHAT, WHY and HOW.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.request_sentences import RequestSentences


if TYPE_CHECKING:
    from nwexpress.application.how_line import HowLine


def checked_sentences(text: str, file: str, how: HowLine) -> RequestSentences:
    sentences = RequestSentences.from_text(text)
    if not sentences.sentences:
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"{file} holds no sentence",
            why="a request needs at least one sentence for its sentence map to cover",
            how=how.command("sentences", "--file", "<request file>"),
        )
    return sentences

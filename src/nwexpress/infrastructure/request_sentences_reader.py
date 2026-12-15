"""The adapter that reads a request file as text, for `nwexpress sentences` and for `next --request`. A file that cannot be read as
text is refused here with WHAT, WHY and HOW; the text then goes to the application's check of its sentences.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.application.sentences_command import checked_sentences
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwexpress.application.how_line import HowLine
    from nwexpress.domain.request_sentences import RequestSentences


def read_request_sentences(file: str, how: HowLine) -> RequestSentences:
    try:
        text = Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"{file} cannot be read as text: {error}",
            why="the sentences of a request are numbered from a text file",
            how=f"make {file} a readable UTF-8 text file, then run {how.command('sentences', '--request', file)}",
        ) from None
    return checked_sentences(text, file, how)

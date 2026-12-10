"""A request split into numbered sentences: the split is decided by the nwcore request-pieces kind; this type numbers them.

The standing sections of the request template restate the process for the executor and no promise tests them, so they are
not request sentences: a sentence map of an oracle need not map them.
"""

from __future__ import annotations

from nwcore.checks.kinds.request_pieces import RequestPiecesSpec, decide_request_pieces
from nwcore.text.sentence import Sentence


STANDING_HEADINGS = frozenset(
    {"Limits and process", "Outputs you owe in the closing record"}
)


def owner_text(text: str) -> str:
    """The text without its standing sections: each line from a standing heading to the next heading is left out."""
    kept: list[str] = []
    standing = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            standing = stripped.lstrip("#").strip() in STANDING_HEADINGS
            continue
        if not standing:
            kept.append(line)
    return "\n".join(kept)


class RequestSentences:
    KEY = "request_sentences"

    def __init__(self, sentences: tuple[Sentence, ...]) -> None:
        self.sentences = sentences
        self._by_id = {sentence.identifier: sentence for sentence in sentences}

    @classmethod
    def from_text(cls, text: str) -> RequestSentences:
        pieces = decide_request_pieces(RequestPiecesSpec(), owner_text(text)).value
        return cls(
            tuple(
                Sentence(f"S{number}", piece)
                for number, piece in enumerate(pieces, start=1)
            )
        )

    def identifiers(self) -> tuple[str, ...]:
        return tuple(sentence.identifier for sentence in self.sentences)

    def find(self, identifier: str) -> Sentence | None:
        return self._by_id.get(identifier)

    def to_values(self) -> list[str]:
        return [sentence.line() for sentence in self.sentences]

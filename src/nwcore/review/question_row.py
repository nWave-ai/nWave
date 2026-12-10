"""One review question as data. Its fields are the only declaration of the columns of a row of questions.toml: each field's
metadata names the TOML column (when it differs from the field name) and the type that parses it. A column added later is
one more field here, and the reader, the renderer and the generator take it from this declaration.

The from column (source) is `list`, `producer:<recipe>` or `skill:<name>`. A row with voice both states the producer's
imperative in do and the reviewer's question in text; locator is `path:line` in the repository, required for a producer row
and checked against the cited template line by the architecture law of the producer voice.

The scope column defaults to locator. The sizes column names the sizes a row is asked in and defaults to all three. The why
column is documentary: the corpus ids or the owner concern a row answers to. The renderer never prints it.

The applies column names the change a row is asked for: "production" asks it only when the change holds a production file,
and an absent column asks it for every change (applies_to)."""

from __future__ import annotations

from dataclasses import dataclass, field

from nwcore.review.parse_question_sizes import parse_question_sizes
from nwcore.review.parse_question_source import parse_question_source
from nwcore.review.question_answerer import QuestionAnswerer
from nwcore.review.question_applies import QuestionApplies
from nwcore.review.question_binding import QuestionBinding
from nwcore.review.question_list import QuestionList
from nwcore.review.question_owner import QuestionOwner
from nwcore.review.question_proof import QuestionProof
from nwcore.review.question_scope import QuestionScope
from nwcore.review.question_size import QuestionSize
from nwcore.review.question_voice import QuestionVoice


_ALL_SIZES = (QuestionSize.S, QuestionSize.M, QuestionSize.L)


@dataclass(frozen=True)
class QuestionRow:
    id: str
    list_name: QuestionList = field(metadata={"column": "list", "parse": QuestionList})
    binding: QuestionBinding = field(metadata={"parse": QuestionBinding})
    answerer: QuestionAnswerer = field(metadata={"parse": QuestionAnswerer})
    proof: QuestionProof = field(metadata={"parse": QuestionProof})
    owner: QuestionOwner = field(metadata={"parse": QuestionOwner})
    text: str
    scope: QuestionScope = field(
        default=QuestionScope.LOCATOR, metadata={"parse": QuestionScope}
    )
    source: str = field(
        default="list",
        metadata={
            "column": "from",
            "parse": parse_question_source,
            "allowed": "list, producer:<recipe> or skill:<name>",
        },
    )
    do: str | None = None
    voice: QuestionVoice = field(
        default=QuestionVoice.REVIEW, metadata={"parse": QuestionVoice}
    )
    condition: str = ""
    applies: QuestionApplies | None = field(
        default=None, metadata={"parse": QuestionApplies}
    )
    locator: str | None = None
    gate: str | None = field(default=None, metadata={"column": "after", "gate": True})
    sizes: tuple[QuestionSize, ...] = field(
        default=_ALL_SIZES,
        metadata={
            "column": "sizes",
            "parse": parse_question_sizes,
            "allowed": "a non-empty array of S, M and L, each named once",
        },
    )
    why: str = ""

    def applies_to(self, production: bool | None) -> bool:
        """Whether the row is asked for a change: a change that holds a production file (True) and a change of unknown content
        (None) ask every row; a change that holds none (False) does not ask a row with applies = "production"."""
        return self.applies is None or production is not False

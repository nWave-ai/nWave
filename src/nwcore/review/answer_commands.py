"""The command a reviewer answers one printed row with, derived from the row's proof type in this one place (ADR-CORE-004).

The packet prints, for each row, the answer command already filled: the candidate, the row id and the answer word are given;
the locator, and on a no the expected and observed text, are placeholders the reviewer replaces. A row of proof case also
asks a red command on a no; an absence row and a reading row refuse one (check_answer). So the parameters printed here are
exactly the ones the shared check requires or forbids for that proof, and a reviewer who follows the printed line cannot
omit a required parameter or invent a flag. Pure: the words are returned, and the caller joins them with its own tool prefix.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.question_proof import QuestionProof


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.review.question_row import QuestionRow


LOCATOR = "<PATH:LINE>"
EXPECTED = "<what the row expects>"
OBSERVED = "<what you observed>"
MISSING_ITEM = "<the missing item>"
RED = "<command that fails on the candidate>"
NOT_JUDGED_REASON = "<the evidence the route requires that is missing>"


def answer_options(row: QuestionRow, word: QuestionAnswer) -> tuple[str, ...]:
    """The options an answer of `word` carries beyond the locator, by the row's proof: a no needs expected and observed, and
    a case row also a red command; a not-judged needs its reason; a yes needs none."""
    if word is QuestionAnswer.YES:
        return ()
    if word is QuestionAnswer.NOT_JUDGED:
        return ("--reason", NOT_JUDGED_REASON)
    observed = MISSING_ITEM if row.proof is QuestionProof.ABSENCE else OBSERVED
    options = ("--expected", EXPECTED, "--observed", observed)
    if row.proof is QuestionProof.CASE:
        options = (*options, "--red", RED)
    return options


def answer_command_words(
    row: QuestionRow,
    candidate: str,
    word: QuestionAnswer,
    no_options: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """The words after the tool name of the command that records `word` for `row` on `candidate`; a no also takes `no_options`."""
    return (
        "review",
        "answer",
        "set",
        "--subject",
        candidate,
        "--question",
        row.id,
        "--answer",
        word.value,
        "--locator",
        LOCATOR,
        *answer_options(row, word),
        *(no_options if word is QuestionAnswer.NO else ()),
    )


def answer_command_lines(
    rows: tuple[QuestionRow, ...],
    candidate: str,
    render: Callable[[tuple[str, ...]], str],
    no_options: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """One yes line and one no line per row, then the one not-judged line; `render` joins the words with the tool prefix."""
    lines = [
        f"{row.id} {word.value}: {render(answer_command_words(row, candidate, word, no_options))}"
        for row in rows
        for word in (QuestionAnswer.YES, QuestionAnswer.NO)
    ]
    if rows:
        words = answer_command_words(rows[0], candidate, QuestionAnswer.NOT_JUDGED)
        at = words.index("--question") + 1
        lines.append("not-judged: " + render((*words[:at], "<ROW>", *words[at + 1 :])))
    return tuple(lines)

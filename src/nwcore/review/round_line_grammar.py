"""The grammar of the review round line, shared by the printers and by the tests that replay their output.

The pattern is built from the same constants the line is printed with: the limit sentence, the mechanical and stage
vocabularies and the NOT_RECORDED label. A line the pattern does not match is not a round line, so a replay removes
exactly the lines the printers wrote and compares the rest.
"""

from __future__ import annotations

import re

from nwcore.review.review_measure import MECHANICAL, NOT_RECORDED, STAGES
from nwcore.review.review_rounds import LIMIT_SENTENCE


def _counts(names: tuple[str, ...]) -> str:
    return ", ".join(rf"{re.escape(name)} \d+" for name in names)


ROUND_LINE = re.compile(
    r"review round \d+ of \d+ \([^()\n]+\)\. "
    rf"(?:{re.escape(LIMIT_SENTENCE)} )?"
    r"findings \d+; "
    rf"mechanical {_counts((*MECHANICAL, NOT_RECORDED))} \(declared\); "
    rf"stage {_counts((*STAGES, NOT_RECORDED))} \(declared\); "
    r"escapes \d+ \(declared\); unknown values \d+\."
)


def split_round_lines(text: str) -> tuple[str, int]:
    """The text without each whole line the round-line grammar matches, and how many lines it removed."""
    kept: list[str] = []
    count = 0
    for line in text.splitlines(keepends=True):
        if ROUND_LINE.fullmatch(line.rstrip("\n")):
            count += 1
        else:
            kept.append(line)
    return "".join(kept), count

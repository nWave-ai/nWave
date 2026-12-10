"""Parses the sizes column of a question row: a non-empty array of the sizes S, M and L, each named once. The array is a list when
read from the TOML source and a tuple in the generated module, so both forms are accepted. Anything else is refused by the
reader, which names the allowed values."""

from __future__ import annotations

from nwcore.review.question_size import QuestionSize


def parse_question_sizes(raw: object) -> tuple[QuestionSize, ...]:
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ValueError(raw)
    sizes = tuple(QuestionSize(item) for item in raw)
    if len(set(sizes)) != len(sizes):
        raise ValueError(raw)
    return sizes

"""Parses the lists column of an answer header: a non-empty array of list names, each named once. The array is a list when read
from the TOML source and a tuple in the generated module, so both forms are accepted. Anything else is refused by the reader,
which names the allowed values."""

from __future__ import annotations

from nwcore.review.question_list import QuestionList


def parse_header_lists(raw: object) -> tuple[QuestionList, ...]:
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ValueError(raw)
    lists = tuple(QuestionList(item) for item in raw)
    if len(set(lists)) != len(lists):
        raise ValueError(raw)
    return lists

"""The rows a reopened review asks: the earlier rejected rounds of the record, their findings and the delta since the latest (ADR-CORE-004 A7).

The rule is nwcore's (nwcore.review.round_rows). This module reads what the rule needs from the record bytes its caller gives
it, in order oldest first, and from git through the examine delta reader. It writes nothing: the caller owns the record file and
its history. The prompt, the round-two packet, the answer admission and the close all call this one function, so they cannot
disagree about which rows a round asks.

A round after a rejection that holds a danger-floor finding asks every printed row (INV5): the record's findings field lists the
floor findings of a rejected review, and the rule is kept whichever earlier round holds one, since a floor finding is always fixed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nwcore.result.outcome import Refused
from nwcore.review.answers_of import answers_of
from nwcore.review.round_rows import round_rows
from nwdes import handoff as h
from nwdes.shell import rewalk_round


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_answer import ReviewAnswer


@dataclass(frozen=True)
class Asked:
    """Whether the review is reopened (an earlier round was rejected), and the printed rows its round asks, in printed order."""

    reopened: bool
    rows: tuple[QuestionRow, ...]


def asked(
    repo_root: str,
    records: Sequence[bytes],
    rows: Sequence[QuestionRow],
    head: str | None,
) -> Asked:
    earlier = _rejected_before(records, head)
    if not earlier:
        return Asked(False, tuple(rows))
    answers: dict[str, ReviewAnswer] = {}
    for record in earlier:
        answers.update(answers_of(record))
    floored = any(record.get("findings") for record in earlier)
    changed = (
        rewalk_round.changed_paths(repo_root, earlier[-1]["commit"], head)
        if head
        else None
    )
    return Asked(True, round_rows(rows, answers, changed, floored=floored))


def _rejected_before(
    records: Sequence[bytes], head: str | None
) -> list[Mapping[str, Any]]:
    """The records that rejected a reviewed commit other than head, oldest first. A record that cannot be read names no round."""
    rejected: list[Mapping[str, Any]] = []
    for raw in records:
        parsed = h.parse_json(raw, "review record")
        if isinstance(parsed, Refused):
            continue
        record = parsed.value
        if not isinstance(record, Mapping):
            continue
        commit = record.get("commit")
        if record.get("outcome") == "rejected" and isinstance(commit, str):
            if commit != head:
                rejected.append(record)
    return rejected

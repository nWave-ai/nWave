"""The examine rounds record of one examination scope: its examination count, its last outcome, its iteration history
and the owner decisions that admitted examinations beyond the bound.

The record is read from its text and written back as its text. A text that does not hold a record is refused; it is
never read as an empty count. The keys ``iterations`` and ``owner_decisions`` are written only when they hold entries,
so a scope with no re-examination keeps the two-key bytes of its first record.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from nwcore.result.checks import checked
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from nwcore.result.outcome import Built, Refused


OUTCOMES = ("accepted", "rejected", "indeterminate", "escalated")
ITERATION_KEYS = ("candidate", "outcome", "re_walked", "kept", "broke_passed")
BASE_KEYS = {"examinations", "last"}


@dataclass(frozen=True)
class ExamineRoundsRecord:
    examinations: int
    last: str
    iterations: tuple[dict, ...] = field(default=())
    owner_decisions: tuple[str, ...] = field(default=())

    @classmethod
    def read(cls, text: str | None, path: str) -> Built[ExamineRoundsRecord] | Refused:
        """The record the text holds; a missing or damaged text is refused, naming the record at path."""
        record = _parse(text)
        if record is None:
            return checked(None, (_damaged(path),))
        return checked(record, ())

    def to_text(self) -> str:
        """The record as the bytes the scope keeps on disk."""
        body: dict = {"examinations": self.examinations, "last": self.last}
        if self.iterations:
            body["iterations"] = list(self.iterations)
        if self.owner_decisions:
            body["owner_decisions"] = list(self.owner_decisions)
        return json.dumps(body)


def _iteration_ok(entry: object) -> bool:
    return (
        isinstance(entry, dict)
        and set(entry) == set(ITERATION_KEYS)
        and (entry["candidate"] is None or isinstance(entry["candidate"], str))
        and entry["outcome"] in OUTCOMES
        and all(
            type(entry[key]) is int and entry[key] >= 0
            for key in ("re_walked", "kept", "broke_passed")
        )
    )


def _parse(text: str | None) -> ExamineRoundsRecord | None:
    if text is None:
        return None
    try:
        raw = json.loads(text)
    except ValueError:
        return None
    if not (
        isinstance(raw, dict)
        and BASE_KEYS <= set(raw) <= BASE_KEYS | {"iterations", "owner_decisions"}
        and type(raw["examinations"]) is int
        and raw["examinations"] >= 0
        and raw["last"] in OUTCOMES
    ):
        return None
    iterations = raw.get("iterations", [])
    owners = raw.get("owner_decisions", [])
    if not (
        isinstance(iterations, list)
        and all(_iteration_ok(entry) for entry in iterations)
        and isinstance(owners, list)
        and all(isinstance(entry, str) and entry.strip() for entry in owners)
    ):
        return None
    return ExamineRoundsRecord(
        examinations=raw["examinations"],
        last=raw["last"],
        iterations=tuple(dict(entry) for entry in iterations),
        owner_decisions=tuple(owners),
    )


def _damaged(path: str) -> Defect:
    return Defect(
        "PartInvalid: examine rounds " + path,
        "the rounds record of this examination scope is damaged, so the examinations "
        "it counts cannot be read.",
        "Restore "
        + path
        + " from a copy, or ask the owner which round count applies; do not delete it "
        "to reset the rounds.",
    )

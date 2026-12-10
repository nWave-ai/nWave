"""The limits catalog as one value: the review rounds, the examine levels, the command bound and the storage threshold, or the reason the file is damaged."""

from __future__ import annotations

import json
from dataclasses import dataclass

from nwcore.domain.rigor.command_bound_limit import CommandBoundLimit
from nwcore.domain.rigor.examine_limit import ExamineLimit
from nwcore.domain.rigor.limits_refusal import LimitsRefusal
from nwcore.domain.rigor.review_limit import ReviewLimit
from nwcore.domain.rigor.storage_limit import StorageLimit
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class Limits:
    """Every limit of the catalog. A value exists only when the whole file is valid; a damaged file has none."""

    review: ReviewLimit
    examine: ExamineLimit
    command_bound: CommandBoundLimit
    storage: StorageLimit

    @classmethod
    def parse(cls, text: object) -> Built[Limits] | Refused:
        """The catalog from its text, or the refusal naming what is wrong; any other argument is refused."""
        if type(text) is not str:
            return LimitsRefusal.damaged("the value read is not text")
        if not text.strip():
            return LimitsRefusal.damaged("the file is empty")
        try:
            document = json.loads(text)
        except (ValueError, RecursionError):
            return LimitsRefusal.damaged("the file is not JSON")
        if type(document) is not dict:
            return LimitsRefusal.damaged(
                "the top level is a JSON array or value, not an object"
            )
        for section in ("review", "examine", "command", "storage"):
            if section not in document:
                return LimitsRefusal.damaged(f"the key {section} is missing")
        review = ReviewLimit.from_section(document["review"])
        if isinstance(review, Refused):
            return review
        examine = ExamineLimit.from_section(document["examine"])
        if isinstance(examine, Refused):
            return examine
        command = CommandBoundLimit.from_section(document["command"])
        if isinstance(command, Refused):
            return command
        storage = StorageLimit.from_section(document["storage"])
        if isinstance(storage, Refused):
            return storage
        return Built(cls(review.value, examine.value, command.value, storage.value))

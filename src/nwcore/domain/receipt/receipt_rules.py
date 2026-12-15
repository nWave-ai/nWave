"""The rules a receipt store's tool supplies beside its flow row: the wording of the shape refusal, the subject reader and the
plain-data rule of the members. A flow row cannot express them, so the tool passes them in as one value."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.receipt.subject_refused import SubjectRefused


@dataclass(frozen=True)
class ReceiptRules:
    shape_reason: str
    subject_of: Callable[[object], str | SubjectRefused]
    plain_data: Callable[[object], object]

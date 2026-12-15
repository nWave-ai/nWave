"""The declared shape of one receipt document: its member names in order, the rule that reads its subject, the plain-data rule
of its members, and the reason its shape check states.

The tool supplies every field. The names are the keys the document is written under. Both callables are typed so that they
return a value and never a refusal by raising:

- subject_of(value) returns the subject text, or SubjectRefused with the reason a value is not a subject;
- plain_data(value) returns JSON-ready data. Data that JSON cannot hold is refused by the encoder as ReceiptEncodeRefused.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.receipt.subject_refused import SubjectRefused


@dataclass(frozen=True)
class ReceiptLayout:
    subject: str
    scope: str
    anchor: str
    entries: str
    shape_reason: str
    subject_of: Callable[[object], str | SubjectRefused]
    plain_data: Callable[[object], object]

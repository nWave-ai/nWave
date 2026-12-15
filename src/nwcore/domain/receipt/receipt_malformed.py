"""The reason a receipt document cannot be read: the text of the failed parse, or of the failed shape check."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReceiptMalformed:
    reason: str

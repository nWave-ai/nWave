"""The write of one receipt succeeded: the location the store wrote it to."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReceiptWritten:
    location: str

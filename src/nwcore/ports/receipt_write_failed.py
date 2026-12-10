"""The write of one receipt failed: the location it was aimed at and the reason the store gives. Nothing is raised."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReceiptWriteFailed:
    location: str
    reason: str

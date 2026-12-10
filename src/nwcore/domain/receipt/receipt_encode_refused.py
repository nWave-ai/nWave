"""A receipt that cannot be written as a document: the reason the encoder gives. Nothing is raised for it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReceiptEncodeRefused:
    reason: str

"""A reference to a fact by its identity, written between a marker of the caller's choice."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FactReference:
    identity: str
    marker: str

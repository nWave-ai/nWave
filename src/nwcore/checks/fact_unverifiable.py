"""A fact that could not be checked, with the reason it could not be checked."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FactUnverifiable:
    reason: str

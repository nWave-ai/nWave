"""A fact that was looked for and is absent, with the reason it is absent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FactMissing:
    reason: str

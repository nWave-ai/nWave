"""One record member the policy asks for."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Member:
    """One record member the policy asks for: its cover, ask sentence, shape line and example."""

    name: str
    cover: str
    ask: str
    shape: str
    example: str
    minimum: int = 0

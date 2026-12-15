"""One [[refusal]] row of a flow pack: the WHAT, WHY and HOW templates of a refusal, and the named holes they declare."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FlowRefusal:
    id: str
    what: str
    why: str
    how: str
    holes: tuple[str, ...]

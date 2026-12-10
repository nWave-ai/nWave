"""A declared [[judge]] row of an api = 1 flow file: its id, the reason it exists and the condition under which it is removed."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JudgeDecl:
    id: str
    reason: str
    remove_when: str

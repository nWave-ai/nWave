"""The decision that no skill is written by this add, with the reason a person reads: the host folder was not found."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SkillsNotInstalled:
    reason: str

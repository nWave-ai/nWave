"""The reviewer who gave a verdict, by name. The caller checks the name's form before it reaches the decision."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Reviewer:
    name: str

"""A subject the layout does not accept: the reason, which the reader states with its own what, why and how."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SubjectRefused:
    reason: str

"""The refusal of a judged step whose declared judges cannot all run: the record is not appended, because accepting it would
skip a judge the flow declares. The refusal is could-not-verify, not a judge's finding."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JudgesNotVerified:
    step_id: str
    missing: tuple[str, ...]

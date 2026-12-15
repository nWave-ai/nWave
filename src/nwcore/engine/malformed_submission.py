"""The refusal of a submission the blind parse left with a problem: the first problem and the step's help."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MalformedSubmission:
    step_id: str
    what: str
    help: str

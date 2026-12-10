"""The command words an approval defect names in its remedy, supplied by the tool that owns the approval."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ApprovalCommands:
    observe: str
    slice_set: str
    junit_example: str

"""A plugin folder the process cannot read whole: the outcome of the reader when a listing or a stat fails, with the OS reason.

Nothing of such a folder is judged, so the check refuses it as one defect and no entry is read.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnlistableFolder:
    reason: str

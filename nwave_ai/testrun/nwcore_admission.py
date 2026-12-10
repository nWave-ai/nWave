"""Where the test queue gets nwcore: the src folder of the checkout it runs in, only when nothing importable provides it.

The decision is pure: it takes whether nwcore is importable and what the checkout's src folder holds, and names
what the start does. Reading the interpreter and changing the import path belong to ``start``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwave_ai.testrun.refusal import Refusal


if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class KeepImportPath:
    """nwcore is importable already: the import path is left as it is."""


@dataclass(frozen=True)
class AddSourceFolder:
    """nwcore is not importable and this folder holds it: the folder joins the import path."""

    folder: Path


@dataclass(frozen=True)
class RefuseMissingNwcore:
    """nwcore is not importable and the folder does not hold it: the start refuses."""

    refusal: Refusal


Admission = KeepImportPath | AddSourceFolder | RefuseMissingNwcore


def decide(importable: bool, folder: Path, holds_nwcore: bool) -> Admission:
    """The admission of a start; a folder is never added when nwcore is importable already."""
    if importable:
        return KeepImportPath()
    if holds_nwcore:
        return AddSourceFolder(folder)
    return RefuseMissingNwcore(
        Refusal(
            what=f"nwcore is not importable, and the src folder next to nwave_ai does not hold it: {folder} has no nwcore package",
            why="the test queue imports nwcore for its free-space and lane folder decisions, so it cannot start without it",
            how="run the queue from a checkout of this repository, or install nwave-ai, or set PYTHONPATH to a src folder that holds nwcore",
        )
    )

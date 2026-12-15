"""The outcome of admitting a folder on a RAM-backed file system: one variant per outcome, kept in one file as a sum type.

A folder that is not RAM-backed has no RAM outcome and is judged by the ordinary storage policy. A lane is never admitted on
RAM. A test project is admitted only inside a RAM temporary folder that a test run marked and placed, and only while its free
space meets the floor the marker declares.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class NotRamBacked:
    """The folder is not on a RAM-backed file system; the ordinary storage policy decides it."""


@dataclass(frozen=True)
class LaneRefused:
    """A delivery lane is never admitted on a RAM-backed folder, whatever marker is near it."""


@dataclass(frozen=True)
class UnmarkedRefused:
    """No test-run marker names the RAM folder the target is in, so the target is not a test project."""


@dataclass(frozen=True)
class SpaceRefused:
    """The RAM folder has less free space in mebibytes than the floor its marker declares."""

    free_mib: int
    floor_mib: int


@dataclass(frozen=True)
class Admitted:
    """A test project inside a marked RAM folder whose free space meets the marker's floor."""

    floor_mib: int


RamAdmission = NotRamBacked | LaneRefused | UnmarkedRefused | SpaceRefused | Admitted

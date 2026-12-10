"""Where a declared test run puts its temporary folder: on RAM, or on disk as the opt-out."""

from __future__ import annotations

from enum import Enum


class Placement(Enum):
    RAM = "ram"
    DISK = "disk"

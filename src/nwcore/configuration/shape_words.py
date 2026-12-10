"""The words of a configuration file a tier cannot use, as one value: the WHY of a file that is not one JSON object, the
example that shows the right shape, its suffix, and the WHY of a file that cannot be read as JSON."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ShapeWords:
    object_why: str
    example: str
    example_suffix: str
    unreadable_why: str

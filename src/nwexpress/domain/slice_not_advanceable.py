"""The refusal of a slice plan to move past its last slice."""

from __future__ import annotations


class SliceNotAdvanceable(ValueError):
    """The current slice is the last slice of the plan: nothing follows it."""

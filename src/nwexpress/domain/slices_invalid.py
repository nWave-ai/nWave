"""The '## Slices' section does not list slices numbered 1..n in order."""

from __future__ import annotations


class SlicesInvalid(ValueError):
    """The '## Slices' section does not list slices numbered 1..n in order; the message names the defect."""

"""Whether a recorded run mode is the interactive one. A plain value decision: the caller reads the mode from its workspace."""

from __future__ import annotations

from nwcore.mode import RunMode


def is_interactive(mode: str | None) -> bool:
    return mode == RunMode.INTERACTIVE

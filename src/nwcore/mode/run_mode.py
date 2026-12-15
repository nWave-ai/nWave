"""The run mode of a delivery: auto or interactive. One workspace binds one mode and keeps it.

Each refusal carries the legacy wording of the run mode, WHAT, WHY and HOW, unchanged.
"""

from __future__ import annotations

from enum import StrEnum

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


class RunMode(StrEnum):
    AUTO = "auto"
    INTERACTIVE = "interactive"

    @classmethod
    def requested(cls, text: str | None) -> Built[RunMode] | Refused:
        """The mode a prompt command was given; a missing or unknown one is refused, naming both values."""
        if text in tuple(member.value for member in cls):
            return Built(cls(text))
        return refuse(
            "prompt needs a mode: pass --mode auto or --mode interactive",
            (
                "auto prints the plain delivery prompt and interactive adds the interactive "
                "protocol that stops for the owner; a prompt without a mode is ambiguous"
            ),
            "run the prompt command again with --mode auto or --mode interactive",
        )

    @classmethod
    def bind(cls, recorded: str | None, requested: str) -> Built[RunMode] | Refused:
        """The mode the workspace keeps; a prompt with the other mode is refused, naming the recorded one."""
        if recorded is None or recorded == requested:
            return Built(cls(requested))
        return refuse(
            f"this workspace runs in {recorded} mode; the prompt asked for {requested}",
            (
                "the mode decides what the prompt asks the executor to do; one workspace "
                "cannot switch between an automatic run and an interactive run"
            ),
            (
                f"run the prompt command again with --mode {recorded}, or initialize a new "
                f"workspace for a {requested} run"
            ),
        )


CHOICES: tuple[str, ...] = tuple(member.value for member in RunMode)

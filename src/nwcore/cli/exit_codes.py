"""The one exit-code table of every nWave command line (ADR-CORE-003 D2.2).

0 is done. 1 is an environment that could not be read or run, or an unexpected failure. 2 is a refusal of the input or
of the state. A refusal names its id in its WHAT line, and the id decides the code: an unreadable input and an
unexpected failure are 1, every other refusal is 2.
"""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    DONE = 0
    UNREADABLE = 1
    REFUSED = 2


UNREADABLE_REFUSALS = frozenset({"InputUnreadable", "UnexpectedFailure"})


def exit_code_of_refusal(refusal_id: str) -> ExitCode:
    """The code of a refusal named by its id."""
    return (
        ExitCode.UNREADABLE if refusal_id in UNREADABLE_REFUSALS else ExitCode.REFUSED
    )

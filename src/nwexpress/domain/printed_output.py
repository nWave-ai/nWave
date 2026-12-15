"""The clause a refusal names for what a command printed: the output lines that hold a path the command was given, else its last lines.

One rule for every refusal that quotes a run's output, so no caller formats the tail again. Pure: the output is a value the caller read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.output_limits import OutputLimits


if TYPE_CHECKING:
    from collections.abc import Sequence


def printed_clause(output: str, argv: Sequence[str], lead: str) -> str:
    """``lead`` followed by the printed lines joined with ' | ', or "" when the run printed nothing.

    The lines are the ones holding a path argument of the command when there are any, else the last OutputLimits.TAIL_LINES lines.
    """
    paths = [argument for argument in argv[1:] if not argument.startswith("-")]
    lines = output.splitlines()
    named = [line.strip() for line in lines if any(path in line for path in paths)]
    shown = named or lines[-OutputLimits.TAIL_LINES :]
    if not shown:
        return ""
    return f"{lead}: " + " | ".join(shown)

"""How a printed line is made: a line break becomes one space, and every other character is kept as it is.

A line break is what str.splitlines() treats as one (LF, CR, VT, FF, the C0 separators, NEL, U+2028, U+2029). Those
characters would end a printed line and split a path or a command across two lines, so each becomes one space. Runs of
spaces, tabs, no-break spaces and ideographic spaces are kept, because they are part of the path the user has. The rule
is one function, so the printer and the guard that decides whether a printed command is still the command cannot drift.
"""

from __future__ import annotations

import re


_LINE_BREAK = re.compile("\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")


def flatten(text: str) -> str:
    """The text as one printed line: each line break is one space, every other character is unchanged."""
    return _LINE_BREAK.sub(" ", text)


def survives_printing(command: str) -> bool:
    """True when the printer leaves the command unchanged, so the command names the path it was built for."""
    return command == flatten(command)

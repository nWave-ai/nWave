"""One command value: exactly one invocation, as the program receives it when no shell reads it.

A command field runs its argument list directly, with no shell. A shell operator outside quotes would therefore reach the
program as an argument and the check would not run as written; a dollar sign or backtick outside single quotes would reach
it as text where a shell would have expanded it. The value is refused here, before anything runs.
Not covered: parentheses, glob patterns, tilde and a leading hash are not operators here; they reach the program as written.
"""

from __future__ import annotations

import shlex
from dataclasses import dataclass

from nwcore.kinds.operator_scan import OperatorScan
from nwcore.kinds.unquoted_operator import UnquotedOperator


@dataclass(frozen=True)
class CommandLine:
    """The argument list of one invocation. Only parse builds it, so a held value has no operator outside quotes."""

    argv: tuple[str, ...]

    @classmethod
    def parse(cls, raw: str) -> CommandLine:
        operator = OperatorScan(raw).first()
        if operator is not None:
            raise UnquotedOperator(operator)
        return cls(tuple(shlex.split(raw)))

    @staticmethod
    def first_invocation(raw: str) -> str | None:
        """A runnable repair line: the words before the first chain operator, each read as the program would receive it.

        A dollar sign or backtick in those words stays text, so the repair line names the value as written and runs.
        None when the value has no word before its first chain operator, or cannot be split at all.
        """
        chain = OperatorScan(raw, expansions=False).first()
        end = len(raw) if chain is None else chain.position
        try:
            words = shlex.split(raw[:end])
        except ValueError:
            return None
        return shlex.join(words) if words else None

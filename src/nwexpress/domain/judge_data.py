"""The declared data of the pure judges: the words and the limits the nwcore kinds are handed as arguments.

Each word list and each limit the moved judges use is held here once. The nwcore kinds hold none of them; a change of a value
here changes the refusal that prints it and nothing else.
"""

from __future__ import annotations


class JudgeData:
    TRIGGER_WORDS = (
        "append",
        "atomic",
        "concurrent",
        "crash",
        "database",
        "fork",
        "fsync",
        "flush",
        "kill",
        "lock",
        "mutex",
        "process",
        "rename",
        "replace",
        "retry",
        "signal",
        "socket",
        "spawn",
        "sqlite",
        "subprocess",
        "thread",
        "transaction",
        "write",
        "write_text",
    )
    SCENARIO_QUOTES = ("'", '"', "`")
    SCENARIO_LITERALS = ("true", "false", "null", "none", "empty")
    NOT_TESTABLE = "not-testable:"

"""Whether a journal's bytes end without a newline: true when there are bytes and the last one is not LF.

Given the whole content it answers for the file; given only its last byte it answers the same, since the test looks at the end.
"""

from __future__ import annotations


def lacks_final_newline(tail: bytes) -> bool:
    return bool(tail) and not tail.endswith(b"\n")

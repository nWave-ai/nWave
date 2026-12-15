"""The candidate-binding decision of a replayed rows answer: refuse or let through, from one stored string and one current string.

A rows answer is kept with the candidate identity it was given for. A replay re-asserts it, so the replay is let through only when
the stored binding and the current identity are both known and equal. Otherwise the decision names the cause and the rows to
answer again (ADR-CORE-004 A5). A record that is not a replay is never refused by this decision.

Pure: no clock, file, process or journal is read; the caller passes the stored value and the current identity.
"""

from __future__ import annotations


def binding_refusal(
    replaying: bool, stored: str | None, identity: str | None, rows: tuple[str, ...]
) -> str | None:
    """The refusal text after the field name, or None when the replay may re-assert the answers."""
    if not replaying:
        return None
    names = ", ".join(rows)
    if identity is None:
        return (
            "cannot be replayed: the candidate identity cannot be read, so the answers cannot be shown to hold for it; "
            f"the rows must be answered again: {names}"
        )
    if stored is None:
        return (
            "has answers with no candidate recorded (written before the binding, or the candidate was unreadable when they "
            f"were given), so they cannot be replayed; the rows must be answered again: {names}"
        )
    if stored == identity:
        return None
    return (
        f"answers were given for candidate {stored} and the candidate is now {identity}, so the rows must be answered again: "
        f"{names}"
    )

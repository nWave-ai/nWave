"""The next-step block the tool prints after a record or a replay: the words of the next state.

The core decides which kind of next state holds and which lines it is worded as; this module supplies the words and the
command only. Pure derivation: no I/O, the shell prints the lines.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.engine.next_kind import NextKind, next_kind
from nwcore.engine.next_report import next_words


@dataclass(frozen=True)
class NextState:
    """The kind of a state, as the core classifies it; the next-step contract reads this kind."""

    kind: NextKind


def next_state(next_step_id: str | None, remaining: tuple[str, ...]) -> NextState:
    return NextState(next_kind(next_step_id, remaining))


class _BlockWording:
    """The block's words: the step to ask for, the handoff, or the steps still waited on, each with the command to run."""

    def __init__(self, command: str) -> None:
        self._command = command

    def ready(self, step_id: str) -> tuple[str, ...]:
        return (f"next step: {step_id}", f"ask for it with: {self._command}")

    def complete(self) -> tuple[str, ...]:
        return (
            "next step: handoff (all steps recorded)",
            f"confirm with: {self._command}",
        )

    def waiting(self, remaining: tuple[str, ...]) -> tuple[str, ...]:
        return (
            f"no step is ready; waiting on: {', '.join(remaining)}",
            f"ask again with: {self._command}",
        )


def next_block(
    next_step_id: str | None, remaining: tuple[str, ...], command: str
) -> tuple[str, ...]:
    return next_words(next_step_id, remaining, _BlockWording(command))

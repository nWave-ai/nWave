"""The refusals of a command bound file, decided as a precondition table over the facts of the file's reading.

The reading is nwcore's; this module holds the table, the facts it reads and the words of each refusal. A file that is not
one JSON object, a file that cannot be read as JSON, and a file whose `command` value is not an object are refused. The
first failing row is the refusal shown.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.application.flow.admit import admit
from nwcore.configuration.tier_refusal_reader import NOT_AN_OBJECT
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.configuration.tier_reading import TierReading
    from nwcore.domain.flow.precondition_table import PreconditionTable


TOP_NOT_OBJECT = "top-not-object"
UNREADABLE = "unreadable"
COMMAND_NOT_OBJECT = "command-not-object"


def refusal_of(reading: TierReading, table: PreconditionTable) -> Refusal | None:
    """The refusal of the file, or None when the file may hold a command bound."""
    failures = admit(table, _facts(reading))
    if not failures:
        return None
    return _WORDS[failures[0].refusal](reading)


def _facts(reading: TierReading) -> dict[str, object]:
    return {
        "top-is-object": not (
            reading.unknown and reading.defects[0].why == NOT_AN_OBJECT
        ),
        "json-readable": not reading.unknown,
        "command-is-object": not reading.defects,
    }


def _top_not_object(reading: TierReading) -> Refusal:
    path = reading.source
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what=f"{path} is not a JSON object",
        why="the configuration is read as a JSON object with a command.bound key",
        how=f'make {path} a JSON object such as {{"command": {{"bound": 600}}}}',
    )


def _unreadable(reading: TierReading) -> Refusal:
    path = reading.source
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what=f"{path} cannot be read as JSON: {reading.defects[0].why}",
        why="a configuration file that cannot be read would silently change the time a command may run",
        how=f"fix {path} so that it holds one JSON object, or remove it",
    )


def _command_not_object(reading: TierReading) -> Refusal:
    path = reading.source
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what=f"`command` in {path} is not an object",
        why="the command bound is declared inside a command object",
        how=f'make `command` in {path} an object such as {{"bound": 600}}',
    )


_WORDS: dict[str, Callable[[TierReading], Refusal]] = {
    TOP_NOT_OBJECT: _top_not_object,
    UNREADABLE: _unreadable,
    COMMAND_NOT_OBJECT: _command_not_object,
}

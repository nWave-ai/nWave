"""Reads the command bound one configuration tier declares, and the bound a record uses: the repository's, then the global one, then the default.

The bound is the seconds every command of a record may run. A file that cannot be read, is not a JSON object, has a
command value that is not an object, or names a bound outside the range is refused: a silent default would change the
time a command is allowed. The refusals of the file are the precondition table of domain/command_bound_reading; this
module reads the file and returns the value. The default and the ceiling are the limits catalog's, passed in by the caller.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwexpress.configuration.keys import COMMAND_BOUND
from nwexpress.domain.command_bound import CommandBound


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.rigor.command_bound_limit import CommandBoundLimit


def read_declared(
    project_root: Path, home: Path, tier: str, limit: CommandBoundLimit
) -> int | None:
    """The bound the tier declares, or None when it declares none."""
    from nwexpress.configuration.admission_vocabulary import SCOPE_COMMAND_BOUND
    from nwexpress.configuration.declared_keys import COMMAND_BOUND_KEY
    from nwexpress.domain.command_bound_reading import refusal_of
    from nwexpress.infrastructure.admission_tables import precondition_table

    reading = COMMAND_BOUND_KEY.tier_reading(tier, project_root, home)
    refused = refusal_of(reading, precondition_table(SCOPE_COMMAND_BOUND))
    if refused is not None:
        raise refused
    if COMMAND_BOUND not in reading.values:
        return None
    return CommandBound.declared(reading.values[COMMAND_BOUND], COMMAND_BOUND, limit)


def effective(project_root: Path, home: Path, limit: CommandBoundLimit) -> int:
    """The repository's declared bound, else the global one, else the catalog's default."""
    for tier in (REPOSITORY, GLOBAL):
        declared = read_declared(project_root, home, tier, limit)
        if declared is not None:
            return declared
    return limit.default

"""The refusals of a run's bound examine level: a bound file that names no level, and a configuration that resolves another one.

Both are preconditions of the binding, decided as tables over named facts by nwcore's runner; this module holds the rows and
the words. The file is read and the configuration is resolved by the caller, so the facts are values.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.application.flow.admit import admit
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.flow.precondition_table import PreconditionTable
    from nwexpress.domain import examine_level


BINDING_MALFORMED = "binding-malformed"
LEVEL_CHANGED = "level-changed"


def shape_refusal(
    path: Path, level: object, source: object, table: PreconditionTable
) -> Refusal | None:
    """The refusal of a bound file whose level is not a catalog name or whose source is not text, else None."""
    failures = admit(
        table,
        {"level-named": level is not None, "source-is-text": isinstance(source, str)},
    )
    if not failures:
        return None
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what=f"{path} does not hold a bound examine level",
        why="the examine level of the run is read from this file, as a name and a source",
        how=f"restore {path} or start a new run in a new workspace with nwexpress init",
    )


def level_changed_refusal(
    recorded: examine_level.Resolved,
    resolved: examine_level.Resolved,
    table: PreconditionTable,
) -> Refusal | None:
    """The refusal of a configuration that resolves another level than the one the run is bound to, else None."""
    failures = admit(
        table,
        {"recorded-level": recorded.name, "resolved-level": resolved.name},
    )
    if not failures:
        return None
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=(
            f"this run is bound to examine level {recorded.name} ({recorded.source}), "
            f"and the configuration now resolves {resolved.name} ({resolved.source})"
        ),
        why="the examine level is fixed once per run; a changed configuration would make one run state two levels",
        how=(
            f"put back the configuration that resolves {recorded.name}, "
            "or start a new run in a new workspace with nwexpress init"
        ),
    )

"""The repository paths a journal's records cite in their path fields, as candidates for a presence fact.

A step the workflow does not declare contributes nothing; the briefer refuses such a journal when it renders it. The
nwcore handoff view holds no reading of the paths, so this one stays in the wrapper.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.mode import Mode


def cited_paths(workflow: Mode, journal: Journal) -> frozenset[str]:
    # nwcore.mode is imported inside the function: a command that never reads a citation must not load it.
    from nwcore.mode import FieldKind

    paths: set[str] = set()
    for record in journal.records:
        step = workflow.find(record.step)
        if step is None:
            continue
        for field in step.fields:
            if field.kind is FieldKind.PATHS and field.name in record.values:
                paths.update(record.values[field.name])
    return frozenset(paths)

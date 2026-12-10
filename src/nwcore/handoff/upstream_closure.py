"""The raw upstream closure of a step: every step it relies on, directly or through another, over the declared needs.

The size plays no part: a step skipped at the current size still counts, as the witness of a dependant covers the whole
closure from the moment the dependant was written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.mode.mode import Mode


def upstream_closure(mode: Mode, step_id: str) -> frozenset[str]:
    step = mode.find(step_id)
    if step is None:
        return frozenset()
    found: set[str] = set()
    pending = list(step.needs)
    while pending:
        need = pending.pop()
        if need in found:
            continue
        found.add(need)
        upstream = mode.find(need)
        if upstream is not None:
            pending.extend(upstream.needs)
    return frozenset(found)

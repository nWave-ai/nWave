from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.unchanged import Unchanged
from nwcore.domain.documents.write import Write


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.documents.output_set import OutputSet
    from nwcore.domain.documents.write_plan import WritePlan


def plan_writes(outputs: OutputSet, existing: Mapping[str, bytes | None]) -> WritePlan:
    return tuple(
        Unchanged(output.path)
        if existing.get(output.path) == output.data
        else Write(output.path, output.data)
        for output in outputs.outputs
    )

"""Checks that each [[judge]] id is a judge the composition root registers. A judge is a named function; an id it does not register
would name a function that never runs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.flow.declared_names import ids_in_order
from nwcore.domain.flow.schema_defect import schema_defect


if TYPE_CHECKING:
    from nwcore.domain.flow.vocabulary import Vocabulary
    from nwcore.result.defect import Defect


def judge_registration_defects(
    top: dict[str, Any], vocabulary: Vocabulary
) -> list[Defect]:
    registered = vocabulary.judges
    listed = ", ".join(sorted(registered)) or "none"
    return [
        schema_defect(
            f"[[judge]] '{id_}' names no judge the composition root registers",
            "a judge runs as the registered judge of its name, so a judge the composition root does not register would never run",
            f"register the judge '{id_}' at the composition root, or rename the [[judge]] row to a registered judge: {listed}",
            origin=f"judge id {id_}",
        )
        for id_ in ids_in_order(top, "judge")
        if id_ not in registered
    ]

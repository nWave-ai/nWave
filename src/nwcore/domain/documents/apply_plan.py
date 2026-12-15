from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.documents.write import Write


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.documents.write_plan import WritePlan


def apply_plan(
    existing: Mapping[str, bytes | None], plan: WritePlan
) -> dict[str, bytes | None]:
    return {
        **existing,
        **{step.path: step.data for step in plan if isinstance(step, Write)},
    }

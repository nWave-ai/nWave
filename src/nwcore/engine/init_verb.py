"""The init verb of the engine: what a workspace receives for a mode, as plain data. The steps it will hold and the template
files its api = 1 declarations name.

Pure: the shell reads the schema, the git baseline and the kit; it checks the template files exist beside the schema,
writes the schema, the baseline and the kit, and copies the bytes of each template file the plan lists. A legacy mode
declares no template, so its plan lists none and its workspace receives no extra file.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.mode import Mode


@dataclass(frozen=True)
class InitPlan:
    step_ids: tuple[str, ...]
    template_files: tuple[str, ...]


def init_plan(mode: Mode) -> InitPlan:
    return InitPlan(
        step_ids=mode.ids,
        template_files=tuple(
            template.file
            for template in mode.api.templates
            if template.file is not None
        ),
    )

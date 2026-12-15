"""One step of a workflow, as data: what it needs, how it repeats or replays, the sizes it is due in and pauses after, and
its fields. The questions it answers are the legacy Step's."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.skill_name import SkillName


@dataclass(frozen=True)
class StepSpec:
    id: str
    title: str
    help: str
    needs: tuple[str, ...]
    repeat: bool
    replay: bool
    verdict: bool
    prereview: bool
    fields: tuple[FieldSpec, ...]
    skills: tuple[SkillName, ...]
    sizes: frozenset[Size] | None
    pauses: frozenset[Size]
    # The declared key whose list is the step's sizes, until Mode.resolved gives the step its sizes; None for a literal list.
    sizes_key: str | None = None

    def field(self, name: str) -> FieldSpec | None:
        return next((field for field in self.fields if field.name == name), None)

    def is_due_for(self, size: Size | None) -> bool:
        """Due for every size when the step names none, and in every step when no size is declared."""
        return self.sizes is None or size is None or size in self.sizes

    def pauses_for(self, size: Size | None) -> bool:
        return size is not None and size in self.pauses

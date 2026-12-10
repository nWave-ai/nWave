"""The declaration nwcore admission decides a submission against: the names of a step's fields, which of them repeat, which
are required, and their item bounds. It is read from the workflow mode only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.admission import FieldDeclaration, StepDeclaration


if TYPE_CHECKING:
    from nwcore.mode import StepSpec


def declaration_of(step: StepSpec) -> StepDeclaration:
    return StepDeclaration(
        tuple(
            FieldDeclaration(
                name=field.name,
                repeated=field.kind.is_multi,
                required=field.required,
                min_items=field.min_items,
                max_items=field.max_items,
            )
            for field in step.fields
        )
    )

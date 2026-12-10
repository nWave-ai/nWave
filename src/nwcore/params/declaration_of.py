"""The admission declaration of a step: one FieldDeclaration per parameter, in declared order."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.admission import StepDeclaration


if TYPE_CHECKING:
    from nwcore.params.parameter import Parameter


def declaration_of(parameters: tuple[Parameter, ...]) -> StepDeclaration:
    return StepDeclaration(
        tuple(parameter.as_declaration() for parameter in parameters)
    )

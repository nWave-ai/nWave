"""The names a step accepts, each with its form: read from the same parameters as the usage and the declaration."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.params.parameter import Parameter
    from nwcore.params.parameter_form import ParameterForm


def accepted_of(
    parameters: tuple[Parameter, ...],
) -> tuple[tuple[str, ParameterForm], ...]:
    return tuple((parameter.name, parameter.form) for parameter in parameters)

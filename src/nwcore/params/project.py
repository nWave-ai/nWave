"""The projection of a declared step: params(mode, step_id, size), a pure function of the mode, the step and the size.

A step the mode does not declare is refused as a value, with WHAT, WHY and HOW; it is never raised.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.params.parameter import Parameter
from nwcore.params.step_params import StepParams
from nwcore.params.untagged import UNTAGGED
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.mode import Mode
    from nwcore.mode.parameter_kind import ParameterKind
    from nwcore.params.untagged import Untagged
    from nwcore.result.outcome import Refused


def params(mode: Mode, step_id: str, size: Size | None) -> Built[StepParams] | Refused:
    step = mode.find(step_id)
    if step is None:
        return refuse(
            f"unknown step '{step_id}': the mode declares no such step",
            "a projection exists only for a step the mode declares, so its usage, names and declaration have one owner",
            f"use one of the declared steps: {', '.join(mode.ids)}",
        )
    parameters = tuple(
        Parameter(field=field, size=size, kind=_kind_of(mode, step.id, field.name))
        for field in step.fields
    )
    return Built(
        StepParams(
            step.id, step.title, step.help, size, parameters, mode.api.form_of(step.id)
        )
    )


def _kind_of(mode: Mode, step_id: str, name: str) -> ParameterKind | Untagged:
    """The kind the tag of this step's field declares, or UNTAGGED: a legacy field has no kind of its own."""
    kind = mode.kind_of(step_id, name)
    return UNTAGGED if kind is None else kind

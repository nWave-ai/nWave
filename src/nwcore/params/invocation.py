"""The corrected invocation of a defective submission: the step id and every declared parameter, given as the command line
gives it, with the valid values kept and the defects corrected in one pass.

The rule, per parameter:
- a repeated parameter keeps its non-blank values (scalars given for it count as items), at most max_items of them; when
  the parameter is required, or it has values, it is padded with placeholders up to its minimum;
- a scalar parameter keeps its first value (an item given for it counts when no scalar is); when it has none and is
  required it gets its placeholder;
- undeclared names are dropped.

The invocation is the step-level part only: the step id and the options, shell-quoted. Syntax problems that the blind parse
reports are not repaired here; the caller refuses them before the invocation is built, as the legacy recorder does.
"""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING

from nwcore.params.field_placeholder import placeholder_of


if TYPE_CHECKING:
    from nwcore.admission import Submission
    from nwcore.params.parameter import Parameter


def invocation(
    step_id: str, parameters: tuple[Parameter, ...], submission: Submission
) -> str:
    tokens = [step_id]
    for parameter in parameters:
        if parameter.form.repeated:
            tokens += _item_tokens(parameter, submission)
        else:
            tokens += _scalar_tokens(parameter, submission)
    return shlex.join(tokens)


def _item_tokens(parameter: Parameter, submission: Submission) -> list[str]:
    field = parameter.field
    given = (
        *submission.scalars_of(parameter.name),
        *submission.items_of(parameter.name),
    )
    values = [value for value in given if value.strip()]
    if field.max_items is not None:
        values = values[: field.max_items]
    if not values and not parameter.required:
        return []
    minimum = max(field.min_items, 1) if parameter.required else field.min_items
    values += [placeholder_of(field, parameter.tag)] * max(0, minimum - len(values))
    return [
        token
        for value in values
        for token in parameter.form.tokens(parameter.name, value)
    ]


def _scalar_tokens(parameter: Parameter, submission: Submission) -> list[str]:
    raw = submission.scalar(parameter.name)
    if raw is None:
        items = submission.items_of(parameter.name)
        raw = items[0] if items else None
    if raw is None:
        if not parameter.required:
            return []
        raw = placeholder_of(parameter.field, parameter.tag)
    return parameter.form.tokens(parameter.name, raw)

"""Admit one blind-parsed record against a step declaration: Built with the declared values, or Refused with every defect.

Structure only: which names the declaration states, which of them are required, how each repeats, and the duplicate
scalars. Every defect is decided in one pass, so the decision names all of them, and the decision does not depend on the
order of the tokens: unknown names come first, ordered by name, then the repeated scalars of declared fields, then each
declared field in declaration order with every shape defect it has. A repeated field given twice as scalars has both a
DUPLICATE and a SCALAR_FOR_REPEATED defect. A field that repeats is kept as the tuple of its raw items,
and a scalar as its raw text; nothing is stripped, converted or checked by value here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.admission.defect_kind import DefectKind
from nwcore.admission.field_defect import FieldDefect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal


if TYPE_CHECKING:
    from nwcore.admission.field_declaration import FieldDeclaration
    from nwcore.admission.step_declaration import StepDeclaration
    from nwcore.admission.submission import Submission


def admit(submission: Submission, declaration: StepDeclaration) -> Built | Refused:
    declared = {declared_field.name for declared_field in declaration.fields}
    defects: list[FieldDefect] = [
        FieldDefect.of(DefectKind.UNKNOWN_NAME, name)
        for name in submission.names()
        if name not in declared
    ]
    duplicated = tuple(
        name for name in submission.repeated_scalars() if name in declared
    )
    defects += [FieldDefect.of(DefectKind.DUPLICATE, name) for name in duplicated]
    values: dict[str, object] = {}
    for declared_field in declaration.fields:
        outcome = _shape(declared_field, submission)
        if isinstance(outcome, FieldDefect):
            defects.append(outcome)
        elif outcome is not None:
            values[declared_field.name] = outcome
    if defects:
        return Refused(Refusal(first=defects[0], rest=tuple(defects[1:])))
    return Built(values)


def _shape(
    declared: FieldDeclaration, submission: Submission
) -> FieldDefect | str | tuple[str, ...] | None:
    name = declared.name
    if declared.repeated:
        return _repeated(declared, submission)
    if submission.items_of(name):
        return FieldDefect.of(DefectKind.ITEMS_FOR_SCALAR, name)
    raw = submission.scalar(name)
    if raw is None:
        return FieldDefect.of(DefectKind.MISSING, name) if declared.required else None
    return raw


def _repeated(
    declared: FieldDeclaration, submission: Submission
) -> FieldDefect | tuple[str, ...] | None:
    name = declared.name
    if submission.scalar(name) is not None:
        return FieldDefect.of(DefectKind.SCALAR_FOR_REPEATED, name)
    items = submission.items_of(name)
    if not items:
        return FieldDefect.of(DefectKind.MISSING, name) if declared.required else None
    if len(items) < declared.min_items:
        return FieldDefect.of(DefectKind.TOO_FEW_ITEMS, name, count=len(items))
    if declared.max_items is not None and len(items) > declared.max_items:
        return FieldDefect.of(
            DefectKind.TOO_MANY_ITEMS,
            name,
            count=len(items),
            rejected=tuple(items[declared.max_items :]),
        )
    blank = tuple(item for item in items if not item.strip())
    if blank:
        return FieldDefect.of(DefectKind.BLANK_ITEM, name, rejected=blank)
    return tuple(items)

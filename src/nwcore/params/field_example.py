"""One valid way to give a field, in the form the record command takes: the example the usage line shows.

A pure port of the legacy Field.example and its list helper. The legacy class keeps its own copy until the cutover.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode.field_kind import FieldKind
from nwcore.params.parameter_form import ParameterForm


if TYPE_CHECKING:
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.parameter_kind import ParameterKind


def example_of(field: FieldSpec, kind: ParameterKind | None) -> str:
    flag = ParameterForm.of(field.kind).flag(field.name)
    if kind is not None:
        return f'{flag}"{kind.placeholder}"'
    match field.kind:
        case FieldKind.TEXT:
            return f'{flag}"<text of at least {max(field.min_chars, 1)} characters>"'
        case FieldKind.ENUM:
            return f"{flag}{field.choices[0]}"
        case FieldKind.INT:
            return f"{flag}1"
        case FieldKind.BOOL:
            return f"{flag}true"
        case FieldKind.PATHS:
            return f"{flag}<existing path>"
        case FieldKind.COMMAND:
            code = 1 if field.expect == "fail" else 0
            return f'{flag}"<command exiting {code}>"'
        case FieldKind.CASES:
            return (
                f'{flag}"I1.empty | <argv> | exit=0,kind=new,baseline-contains=<text>"'
            )
        case FieldKind.SCENARIOS:
            return f'{flag}"SC1 | P1 | GIVEN <data with a digit> | WHEN <input> | THEN <result with a digit>"'
        case FieldKind.CONFLICTS:
            return f'{flag}"S1 | NONE | <reason of at least 20 characters naming what was checked>"'
        case _:
            return f'{flag}"{_list_example(field)}"'


def _list_example(field: FieldSpec) -> str:
    if field.covers is not None:
        return "P1 => test_name"
    if field.covers_sentences is not None:
        return "S1 => P1"
    if field.cross_with is not None:
        return "I1.empty => case => expected result"
    if field.decides is not None:
        return "S2: <decision of at least 20 characters>"
    if field.review:
        return "REV1 | reviewer=ID | findings=<text> | resolution=<text>"
    if field.contract == "law":
        return "LAW1 | <law> | generator=test_name | observation=<text> | mutant=<text>"
    if field.contract == "message":
        return "MSG1 | <input> | <what> | <why> | <how> | test=test_name"
    if field.contract == "invariant":
        return "INV1 | <invariant> | witness=<file>:<symbol> | bypass=none"
    if field.contract == "model":
        return "INV1 | <model invariant name> | witness=<file>:<symbol>"
    if field.contract == "stateless":
        return "<reason of at least 30 characters>"
    if field.ids:
        return f"{field.ids[0]}: pass - <evidence of at least {max(field.evidence_chars or 1, 1)} characters>"
    return "<item>"

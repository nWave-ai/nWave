"""The placeholder of a field: the text a corrected invocation shows where the executor must supply content the tool cannot
know.

A pure port of the legacy Field.placeholder. The legacy class keeps its own copy until the cutover.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode.field_kind import FieldKind


if TYPE_CHECKING:
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.parameter_kind import ParameterKind


def placeholder_of(field: FieldSpec, kind: ParameterKind | None) -> str:
    if kind is not None:
        return kind.placeholder
    match field.kind:
        case FieldKind.TEXT:
            return f"<text of at least {max(field.min_chars, 1)} characters>"
        case FieldKind.ENUM:
            return f"<one of {'|'.join(field.choices)}>"
        case FieldKind.INT:
            return "<integer>"
        case FieldKind.BOOL:
            return "<true|false>"
        case FieldKind.PATHS:
            return "<existing path>"
        case FieldKind.CASES:
            return "<ID | ARGV | EXPECT>"
        case FieldKind.SCENARIOS:
            return "<ID | PROMISE | GIVEN ... | WHEN ... | THEN ...>"
        case FieldKind.CONFLICTS:
            return "<ID | NONE | reason> or <ID | CONFLICT | existing behaviour | question?>"
        case FieldKind.COMMAND:
            return {
                "pass": "<command exiting 0>",
                "fail": "<command exiting non-zero>",
            }.get(field.expect or "", "<command>")
        case FieldKind.LIST if field.covers is not None:
            return "<ID => test that proves it>"
        case FieldKind.LIST if field.covers_sentences is not None:
            return "<ID => promise ids, or not-testable: reason>"
        case FieldKind.LIST if field.cross_with is not None:
            return "<ID => case => expected result>"
        case FieldKind.LIST if field.ids:
            return "<ID: pass - evidence | fixed:evidence | n/a:reason>"
        case FieldKind.LIST if field.decides is not None:
            return "<ID: decision of at least 20 characters>"
        case _:
            return "<item>"

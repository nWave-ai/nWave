"""Lowers one [[step.field]] to the Spec leaf its kind names. Pure, one way; used by the new flows only.

What the leaf carries: the kind (a scalar kind is one leaf named by the kind; a multi-valued kind is an array of its item leaf),
the closed choices of an enum, and the minimum item count of a multi-valued kind (the field engine's minimum: one for a required
multi-valued field, which is the legacy default).

What the leaf does not carry, and the field engine still checks: the field's own required flag (the record's required set carries
that), its maximum item count, its minimum characters, the blank-text rule of a text field, and the value rules of a field (expect,
covers, cross_with, decides, and the rest), which the record or a named judge carries. The lowering therefore accepts at least
what the field engine accepts.

Narrowed law (ADR-CORE-002 L1 is not established in its proposed form): for each non-blank raw value of a text, integer or enum
field, the lowered leaf accepts the value the field engine decides exactly when the engine accepts the raw input; for each
multi-valued field, the lowered array accepts an item list exactly when the engine admits it, for counts from one up to the minimum
plus one and never above the maximum, and refuses one scalar where a list is declared. The law is pinned by
tests/nwcore/flow/test_flow_field_to_spec_bridge_law.py, which also names each dropped constraint as a counterexample.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.schema.spec import Spec
from nwcore.domain.schema.spec_builders import array, enum
from nwcore.mode.field_kind import FieldKind


if TYPE_CHECKING:
    from nwcore.mode.field_spec import FieldSpec


SCALAR_LEAVES = {
    FieldKind.TEXT: "text",
    FieldKind.INT: "int",
    FieldKind.BOOL: "bool",
    FieldKind.COMMAND: "command",
    FieldKind.TYPESAFE: "typesafe",
}
ITEM_LEAVES = {
    FieldKind.LIST: "text",
    FieldKind.PATHS: "path",
    FieldKind.CASES: "case",
    FieldKind.SCENARIOS: "scenario",
    FieldKind.CONFLICTS: "conflict",
}


def field_to_spec(field: FieldSpec) -> Spec:
    if field.kind is FieldKind.ENUM:
        return enum(*field.choices)
    if field.kind in ITEM_LEAVES:
        return array(Spec(ITEM_LEAVES[field.kind]), minimum=field.min_items)
    return Spec(SCALAR_LEAVES[field.kind])

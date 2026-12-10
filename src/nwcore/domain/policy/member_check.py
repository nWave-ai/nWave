"""The checks of one member table: the record shape gates it, then each field is checked in turn."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.policy.member import Member
from nwcore.domain.policy.table_facts import is_text, minimum_is_valid, unknown_keys


if TYPE_CHECKING:
    from nwcore.domain.policy.policy_entry import PolicyEntry
    from nwcore.domain.policy.policy_spec import PolicySpec
    from nwcore.domain.policy.record_shape import RecordShape
    from nwcore.result.defect import Defect


def _shape_refusal(entry: PolicyEntry, shape: RecordShape, spec: PolicySpec):
    if entry.name not in shape.members:
        return (spec.refusals.not_member(entry),)
    if not shape.takes_verb(entry.name):
        return (spec.refusals.no_verb(entry),)
    return ()


def _text_defects(entry: PolicyEntry, spec: PolicySpec) -> tuple[Defect, ...]:
    return tuple(
        spec.refusals.text(entry, key)
        for key in spec.text_fields
        if not is_text(entry.table.get(key))
    )


def _minimum_defects(entry: PolicyEntry, spec: PolicySpec) -> tuple[Defect, ...]:
    if minimum_is_valid(entry.table.get("minimum", 0)):
        return ()
    return (spec.refusals.minimum(entry),)


def _unknown_member_defects(entry: PolicyEntry, spec: PolicySpec):
    return tuple(
        spec.refusals.unknown_member_key(entry, key)
        for key in unknown_keys(entry.table, spec.member_fields)
    )


def _field_defects(entry: PolicyEntry, shape: RecordShape, spec: PolicySpec):
    return (
        *spec.cover_defects(entry, shape),
        *_text_defects(entry, spec),
        *_minimum_defects(entry, spec),
        *_unknown_member_defects(entry, spec),
    )


def _built_member(entry: PolicyEntry) -> Member:
    table = entry.table
    return Member(
        entry.name,
        table.get("cover", ""),
        table["ask"],
        table["shape"],
        table["example"],
        table.get("minimum", 0),
    )


def check_member(entry: PolicyEntry, shape: RecordShape, spec: PolicySpec):
    refusal = _shape_refusal(entry, shape, spec)
    if refusal:
        return None, refusal
    defects = _field_defects(entry, shape, spec)
    if defects:
        return None, defects
    return _built_member(entry), ()

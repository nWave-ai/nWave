"""Parse policy text into a checked Policy: every construction gap at once, or the refusal of the text."""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING

from nwcore.domain.policy.member_check import check_member
from nwcore.domain.policy.policy import Policy
from nwcore.domain.policy.policy_entry import PolicyEntry
from nwcore.domain.policy.record_shape import RecordShape
from nwcore.domain.policy.role_check import check_role
from nwcore.result.checks import checked


if TYPE_CHECKING:
    from nwcore.domain.policy.policy_spec import PolicySpec
    from nwcore.result.defect import Defect


def _section(kind: str, data: Mapping, spec: PolicySpec):
    """The named tables of one section in file order. A section that is not a table holds no names: one defect."""
    if kind not in data:
        return [], ()
    section = data[kind]
    if isinstance(section, Mapping):
        return [PolicyEntry(kind, name, table) for name, table in section.items()], ()
    return [], (spec.refusals.section_not_table(kind, section),)


def _check_table(entry: PolicyEntry, check: Callable, spec: PolicySpec):
    if isinstance(entry.table, Mapping):
        return check(entry)
    return None, (spec.refusals.not_table(entry),)


def _check_tables(entries: list[PolicyEntry], check: Callable, spec: PolicySpec):
    """Each named table in file order: the checked values by name, and every defect in order."""
    values, defects = {}, []
    for entry in entries:
        value, problems = _check_table(entry, check, spec)
        defects.extend(problems)
        if value is not None:
            values[entry.name] = value
    return values, defects


def _table_defects(data: Mapping, spec: PolicySpec) -> tuple[Defect, ...]:
    declared = {spec.member_table, spec.role_table}
    return tuple(
        spec.refusals.unknown_table(key) for key in sorted(set(data) - declared)
    )


def _checked_policy(data: Mapping, shape: RecordShape, spec: PolicySpec):
    member_entries, member_section = _section(spec.member_table, data, spec)
    members, member_defects = _check_tables(
        member_entries,
        lambda entry: check_member(entry, shape, spec),
        spec,
    )
    role_entries, role_section = _section(spec.role_table, data, spec)
    roles, role_defects = _check_tables(
        role_entries,
        lambda entry: check_role(entry, members, spec),
        spec,
    )
    defects = (
        *_table_defects(data, spec),
        *member_section,
        *member_defects,
        *role_section,
        *role_defects,
    )
    return Policy(members, roles), defects


def parse_policy(text: str, shape: Mapping[str, tuple[bool, bool]], spec: PolicySpec):
    """Parse policy text against the shape {member: (has a verb, is a list of records)}."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        return checked(None, (spec.refusals.not_toml(error),))
    policy, defects = _checked_policy(data, RecordShape(shape), spec)
    return checked(policy, defects)

"""The checks of one role table: its asks are a list of member names, each named once, each declared, and nothing else."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.policy.table_facts import (
    duplicated_items,
    is_name_list,
    undeclared_items,
    unknown_keys,
)


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.policy.policy_entry import PolicyEntry
    from nwcore.domain.policy.policy_spec import PolicySpec


def _duplicate_defects(entry: PolicyEntry, spec: PolicySpec):
    return tuple(
        spec.refusals.duplicate_ask(entry, item)
        for item in duplicated_items(entry.table["asks"])
    )


def _undeclared_defects(entry: PolicyEntry, members: Mapping, spec: PolicySpec):
    return tuple(
        spec.refusals.undeclared_ask(entry, item)
        for item in undeclared_items(entry.table["asks"], members)
    )


def _unknown_role_defects(entry: PolicyEntry, spec: PolicySpec):
    return tuple(
        spec.refusals.unknown_role_key(entry, key)
        for key in unknown_keys(entry.table, ("asks",))
    )


def check_role(entry: PolicyEntry, members: Mapping, spec: PolicySpec):
    if not is_name_list(entry.table.get("asks")):
        return None, (spec.refusals.asks_not_list(entry),)
    defects = (
        *_duplicate_defects(entry, spec),
        *_undeclared_defects(entry, members, spec),
        *_unknown_role_defects(entry, spec),
    )
    if defects:
        return None, defects
    return tuple(entry.table["asks"]), ()

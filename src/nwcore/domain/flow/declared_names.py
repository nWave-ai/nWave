"""The names a flow pack declares, read from its raw tables: the ids of each referable table, and the members of each record.

A table's ids are the valid string ids of its rows, whatever else the row holds; a reference is checked against them, so a
reference never depends on whether the reader of its own table succeeded.
"""

from __future__ import annotations

from typing import Any

from nwcore.domain.flow.grammar import REFERABLE


def declared_ids(top: dict[str, Any]) -> dict[str, frozenset[str]]:
    return {name: frozenset(ids_in_order(top, name)) for name in REFERABLE}


def ids_in_order(top: dict[str, Any], key: str) -> tuple[str, ...]:
    """The valid string ids of one table's rows, in file order, each once."""
    return tuple(
        dict.fromkeys(
            entry["id"]
            for entry in _rows(top.get(key, []))
            if isinstance(entry.get("id"), str) and entry["id"].strip()
        )
    )


def members_by_record(top: dict[str, Any]) -> dict[str, frozenset[str]]:
    members: dict[str, frozenset[str]] = {}
    for entry in _rows(top.get("record", [])):
        id_ = entry.get("id")
        table = entry.get("members")
        if isinstance(id_, str) and id_ not in members and isinstance(table, dict):
            members[id_] = frozenset(table)
    return members


def _rows(entries: Any) -> list[dict[str, Any]]:
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, dict)]

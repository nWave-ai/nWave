"""Reads the [[record]] tables: each record's schema, checked in full, then lowered to frozen Specs when the pack is clean.

Every defect of the table is appended to the caller's list: a root's id, kind and keys; its members, required set, identity,
exclusive set, values, item, minimum, key and total; each node's kind, keys and values; each 'of' that names no declared record;
and each back edge of the record graph, since a record that reaches itself through its members has no finite shape. The
lowering runs only when no defect was added, so it never meets a reference it cannot resolve.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.flow.flow_record import FlowRecord
from nwcore.domain.flow.record_grammar import (
    IDENTITY_PATTERN,
    NODE_KEYS,
    NODE_KINDS,
    ROOT_KEYS,
    ROOT_KINDS,
)
from nwcore.domain.flow.record_lowering import lower_root
from nwcore.domain.flow.schema_defect import schema_defect


if TYPE_CHECKING:
    from nwcore.result.defect import Defect


TABLE = "[[record]]"


def read_records(entries: Any, defects: list[Defect]) -> tuple[FlowRecord, ...]:
    if not isinstance(entries, list):
        defects.append(
            schema_defect(
                f"{TABLE} must be an array of tables",
                f"each {TABLE} row is one record schema, and a value that is not an array of tables declares nothing",
                f"write each {TABLE} as its own table header, one per record",
                origin=f"{TABLE} not an array",
            )
        )
        return ()
    before = len(defects)
    rows = [
        (index, entry, _where(index, entry)) for index, entry in enumerate(entries, 1)
    ]
    records: dict[str, dict[str, Any]] = {}
    where_of: dict[str, str] = {}
    for index, entry, where in rows:
        if not isinstance(entry, dict):
            defects.append(_not_a_table(index, where))
            continue
        id_ = entry.get("id")
        if not _is_text(id_):
            defects.append(_needs_id(where, index))
        elif id_ in records:
            defects.append(_repeated_id(where, id_, index))
        else:
            records[id_] = entry
            where_of[id_] = where
    known = frozenset(records)
    for index, entry, where in rows:
        if isinstance(entry, dict):
            _root(entry, where, index, known, defects)
    _cycles(records, where_of, known, defects)
    if len(defects) > before:
        return ()
    return _lowered(records)


def _where(index: int, entry: Any) -> str:
    id_ = entry.get("id") if isinstance(entry, dict) else None
    return f"{TABLE} '{id_}'" if _is_text(id_) else f"{TABLE} row {index}"


def _root(
    entry: dict[str, Any],
    where: str,
    index: int,
    known: frozenset[str],
    defects: list[Defect],
) -> None:
    kind = entry.get("kind")
    if kind not in ROOT_KINDS:
        defects.append(_kind_defect(where, index, kind, "root", ROOT_KINDS))
        return
    _unknown_keys(entry, ROOT_KEYS[kind], where, index, kind, defects)
    if kind == "record":
        _record_root(entry, where, index, known, defects)
    elif kind == "enum":
        _enum_values(entry, where, index, "values", defects)
    elif kind == "array":
        _item(entry, where, index, known, defects)
        _minimum(entry, where, index, defects)
    else:
        _item(entry, where, index, known, defects)
        _table_key(entry, where, index, defects)


def _record_root(
    entry: dict[str, Any],
    where: str,
    index: int,
    known: frozenset[str],
    defects: list[Defect],
) -> None:
    members = entry.get("members")
    if not isinstance(members, dict) or not members:
        defects.append(
            schema_defect(
                f"{where} needs a 'members' table with at least one member",
                "a record names the members it holds, and a record with no member has nothing to check",
                f"add a 'members' table with at least one member to {where}",
                origin=f"{TABLE} row {index} members",
            )
        )
        members = {}
    for name, node in members.items():
        _node(node, f"{where} member '{name}'", index, known, defects)
    _member_list(entry, "required", members, where, index, defects)
    _member_list(entry, "exclusive", members, where, index, defects)
    identity = entry.get("identity")
    if identity is not None:
        if not isinstance(identity, str) or not IDENTITY_PATTERN.fullmatch(identity):
            defects.append(
                schema_defect(
                    f"{where} has identity '{identity}'",
                    "an identity is a prefix of capital letters, such as S, so each row it issues can be numbered from it",
                    f"set the identity of {where} to capital letters, such as S",
                    origin=f"{TABLE} row {index} identity",
                )
            )
        elif "id" in members:
            defects.append(
                schema_defect(
                    f"{where} declares the member 'id' and an identity",
                    "the identity owns the 'id' key of a row, so a member of that name would be overwritten",
                    f"rename the member 'id' of {where}",
                    origin=f"{TABLE} row {index} identity id",
                )
            )


def _member_list(  # noqa: PLR0913, PLR0917 - the row, its key, its members, its place, its index and the defects are the six inputs of one check
    entry: dict[str, Any],
    key: str,
    members: dict[str, Any],
    where: str,
    index: int,
    defects: list[Defect],
) -> None:
    if key not in entry:
        return
    names = entry[key]
    if not isinstance(names, list) or not all(_is_text(name) for name in names):
        defects.append(
            schema_defect(
                f"{where} needs '{key}' to be a list of member names",
                f"'{key}' names members of the record, and any other value names nothing",
                f"set '{key}' of {where} to a list of member names",
                origin=f"{TABLE} row {index} {key} list",
            )
        )
        return
    for name in dict.fromkeys(names):
        if names.count(name) > 1:
            defects.append(
                schema_defect(
                    f"{where} lists '{name}' twice in '{key}'",
                    f"'{key}' is a set of member names, and a name listed twice says nothing new",
                    f"list '{name}' once in '{key}' of {where}",
                    origin=f"{TABLE} row {index} {key} repeats {name}",
                )
            )
        if name not in members:
            defects.append(
                schema_defect(
                    f"{where} names '{name}' in '{key}', which it does not declare as a member",
                    f"a '{key}' name must be a declared member, or the record could never be checked against it",
                    f"declare member '{name}' of {where}, or remove it from '{key}'",
                    origin=f"{TABLE} row {index} {key} {name} not a member",
                )
            )


def _enum_values(
    entry: dict[str, Any], where: str, index: int, key: str, defects: list[Defect]
) -> None:
    values = entry.get(key)
    if (
        not isinstance(values, list)
        or not values
        or not all(_is_text(value) for value in values)
        or len(set(values)) != len(values)
    ):
        defects.append(
            schema_defect(
                f"{where} needs '{key}' to be a non-empty list of distinct strings",
                "an enum is closed: its values are the only ones a record may hold, so they must be listed and distinct",
                f"list the values of {where} as distinct non-empty strings",
                origin=f"{TABLE} row {index} {key}",
            )
        )


def _item(
    entry: dict[str, Any],
    where: str,
    index: int,
    known: frozenset[str],
    defects: list[Defect],
) -> None:
    if "item" not in entry:
        defects.append(
            schema_defect(
                f"{where} needs an 'item' node",
                "an array or a table holds rows of one item node, and the node says what a row is",
                f"add an 'item' table to {where}",
                origin=f"{TABLE} row {index} item missing",
            )
        )
        return
    _node(entry["item"], f"{where} item", index, known, defects)


def _minimum(
    entry: dict[str, Any], where: str, index: int, defects: list[Defect]
) -> None:
    if "minimum" in entry and not _whole(entry["minimum"]):
        defects.append(
            schema_defect(
                f"{where} has minimum {entry['minimum']!r}",
                "a minimum counts rows, so it is a whole number of zero or more",
                f"set the minimum of {where} to a whole number, such as 1",
                origin=f"{TABLE} row {index} minimum",
            )
        )


def _table_key(
    entry: dict[str, Any], where: str, index: int, defects: list[Defect]
) -> None:
    if not _is_text(entry.get("key")):
        defects.append(
            schema_defect(
                f"{where} needs a non-empty 'key'",
                "a table is read by its key, and a table without one has no row to find",
                f"name the key of {where}, such as S",
                origin=f"{TABLE} row {index} key",
            )
        )
    if "total" in entry and not isinstance(entry["total"], bool):
        defects.append(
            schema_defect(
                f"{where} needs 'total' to be true or false",
                "'total' says whether every key must be present, and only a boolean answers that",
                f"set 'total' of {where} to true or false",
                origin=f"{TABLE} row {index} total",
            )
        )


def _node(
    node: Any,
    where: str,
    index: int,
    known: frozenset[str],
    defects: list[Defect],
) -> None:
    if not isinstance(node, dict):
        defects.append(
            schema_defect(
                f"{where} must be a table with a kind",
                "a member is a node, and a node names its kind in its table",
                f"write {where} as a table with a kind, such as text",
                origin=f"{where} not a node",
            )
        )
        return
    kind = node.get("kind")
    if kind not in NODE_KINDS:
        defects.append(_kind_defect(where, index, kind, "node", NODE_KINDS))
        return
    _unknown_keys(node, NODE_KEYS[kind], where, index, kind, defects)
    if kind == "enum":
        _enum_values(node, where, index, "values", defects)
    elif kind == "array":
        _item(node, where, index, known, defects)
        _minimum(node, where, index, defects)
    elif kind == "table":
        _item(node, where, index, known, defects)
        _table_key(node, where, index, defects)
    elif kind == "map":
        _node(node.get("value"), f"{where} value", index, known, defects)
    elif kind == "record":
        target = node.get("of")
        if not _is_text(target):
            defects.append(
                schema_defect(
                    f"{where} needs 'of' to name a record",
                    "a record node refers to a declared record by its id",
                    f"set 'of' of {where} to the id of a [[record]] row",
                    origin=f"{where} of missing",
                )
            )
        elif target not in known:
            defects.append(
                schema_defect(
                    f"{where} names record '{target}', which no [[record]] row declares",
                    "a record node refers only to a declared record, so a reference to an undeclared record has no shape",
                    f"declare a [[record]] row with id '{target}', or name a declared record in {where}",
                    origin=f"{where} of {target}",
                )
            )


def _cycles(
    records: dict[str, dict[str, Any]],
    where_of: dict[str, str],
    known: frozenset[str],
    defects: list[Defect],
) -> None:
    edges = {id_: _targets_of(entry, known) for id_, entry in records.items()}
    state: dict[str, int] = {}

    def visit(node: str) -> None:
        state[node] = 1
        for target in edges[node]:
            if state.get(target) == 1:
                defects.append(_back_edge(where_of[node], node, target))
            elif target not in state:
                visit(target)
        state[node] = 2

    for id_ in records:
        if id_ not in state:
            visit(id_)


def _targets_of(entry: dict[str, Any], known: frozenset[str]) -> tuple[str, ...]:
    if entry.get("kind") == "record" and isinstance(entry.get("members"), dict):
        nodes = list(entry["members"].values())
    elif entry.get("kind") in ("array", "table"):
        nodes = [entry.get("item")]
    else:
        nodes = []
    found: list[str] = []
    for node in nodes:
        found.extend(_refs_of(node))
    return tuple(dict.fromkeys(target for target in found if target in known))


def _refs_of(node: Any) -> list[str]:
    if not isinstance(node, dict):
        return []
    if node.get("kind") == "record":
        return [node["of"]] if _is_text(node.get("of")) else []
    if node.get("kind") in ("array", "table", "map"):
        return _refs_of(node.get("item", node.get("value")))
    return []


def _back_edge(where: str, node: str, target: str) -> Defect:
    return schema_defect(
        f"{where} refers to record '{target}', which refers back to '{node}'",
        "a record that reaches itself through its members has no finite shape, so it cannot be built or checked",
        f"break the cycle: change one member of '{node}' or '{target}' that names the other to text or an enum",
        origin=f"record {node} refers to {target} cycle",
    )


def _lowered(records: dict[str, dict[str, Any]]) -> tuple[FlowRecord, ...]:
    cache: dict[str, Any] = {}

    def spec_of(id_: str) -> Any:
        if id_ not in cache:
            cache[id_] = lower_root(records[id_], spec_of)
        return cache[id_]

    return tuple(FlowRecord(id_, spec_of(id_)) for id_ in records)


def _unknown_keys(  # noqa: PLR0913, PLR0917 - the node, its allowed keys, its place, its index, its kind and the defects are the six inputs of one check
    entry: dict[str, Any],
    allowed: frozenset[str],
    where: str,
    index: int,
    kind: str,
    defects: list[Defect],
) -> None:
    for key in entry:
        if key not in allowed:
            defects.append(
                schema_defect(
                    f"{where} has key '{key}', which a {kind} does not take; allowed keys: {', '.join(sorted(allowed))}",
                    f"a {kind} holds only its named keys, so a key outside them would be silently ignored",
                    f"remove the key '{key}' from {where}",
                    origin=f"{TABLE} row {index} key {key}",
                )
            )


def _kind_defect(
    where: str, index: int, kind: Any, level: str, allowed: tuple[str, ...]
) -> Defect:
    shown = f"'{kind}'" if isinstance(kind, str) else "no kind"
    return schema_defect(
        f"{where} has {shown} as its {level} kind",
        f"a {level} is one of {', '.join(allowed)}, and any other kind has no shape to check",
        f"set the kind of {where} to one of {', '.join(allowed)}",
        origin=f"{TABLE} row {index} {level} kind",
    )


def _not_a_table(index: int, where: str) -> Defect:
    return schema_defect(
        f"{where} must be a table",
        "each record is one declaration in a table of its own",
        f"write row {index} of {TABLE} as a table with its named keys",
        origin=f"{TABLE} row {index} not a table",
    )


def _needs_id(where: str, index: int) -> Defect:
    return schema_defect(
        f"{where} needs a non-empty 'id'",
        "an id names the record, and a record without one cannot be referred to",
        f"give {TABLE} row {index} a non-empty 'id'",
        origin=f"{TABLE} row {index} id",
    )


def _repeated_id(where: str, id_: str, index: int) -> Defect:
    return schema_defect(
        f"two {TABLE} rows share the id '{id_}'",
        "an id names one record, and two records with one id cannot both be the record a reference means",
        f"give {TABLE} row {index} its own id",
        origin=f"{TABLE} row {index} repeats id {id_}",
    )


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0

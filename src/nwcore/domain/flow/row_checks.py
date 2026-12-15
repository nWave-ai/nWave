"""The cross-checks of the flow tables: every reference names a declared row or a registered name, every registered cell name is
registered, and every section pick names a member of the record its projection holds. Each defect is one (row, column, name),
reported once, in row order.

A column that refers to declared rows and names a registered kind (a projection's record) accepts either. The declared ids and
the record members are read from the raw tables by declared_names, so a check does not depend on whether another table read
cleanly.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.flow.schema_defect import schema_defect


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.flow.table_grammar import TableGrammar
    from nwcore.domain.flow.table_row import TableRow
    from nwcore.domain.flow.vocabulary import Vocabulary
    from nwcore.result.defect import Defect


def check_references(
    grammar: TableGrammar,
    rows: tuple[TableRow, ...],
    declared: Mapping[str, frozenset[str]],
    members: Mapping[str, frozenset[str]],
    vocabulary: Vocabulary,
) -> list[Defect]:
    defects: list[Defect] = []
    for row in rows:
        for column in grammar.columns:
            if column.name not in row.values:
                continue
            for name in _names_of(row.values[column.name], column.kind):
                if column.refers and not (
                    column.vocabulary and name in vocabulary.names_of(column.vocabulary)
                ):
                    defects.extend(
                        _unknown_reference(
                            row, column.name, name, column.refers, declared
                        )
                    )
                elif column.vocabulary and not column.refers:
                    defects.extend(
                        _unregistered(
                            row, column.name, name, column.vocabulary, vocabulary
                        )
                    )
                if column.member_of and _is_declared(row, column.member_of, members):
                    defects.extend(
                        _non_member(row, column.name, name, column.member_of, members)
                    )
    return defects


def check_section_picks(
    sections: tuple[TableRow, ...],
    projections: tuple[TableRow, ...],
    members: Mapping[str, frozenset[str]],
) -> list[Defect]:
    """Each section's pick names a member of the record of the projection it belongs to; a section whose projection or record
    is unknown is left to the reference checks, which already name it."""
    record_of = _record_of(projections)
    defects: list[Defect] = []
    for row in sections:
        projection = row.values.get("projection")
        pick = row.values.get("pick")
        record = record_of.get(projection) if isinstance(projection, str) else None
        if record is None or not isinstance(pick, str) or record not in members:
            continue
        if pick in members[record]:
            continue
        defects.append(
            schema_defect(
                f"{row.origin} names '{pick}' in 'pick', which record '{record}' does not declare as a member",
                "a section prints one member of the record its projection holds, so a pick that is not a member would print nothing",
                f"pick a member of record '{record}', or add '{pick}' to its members",
                origin=f"{row.origin} pick {pick} member",
            )
        )
    return defects


def check_projection_records(
    projections: tuple[TableRow, ...],
    declared_records: frozenset[str],
    pack_members: Mapping[str, frozenset[str]],
) -> list[Defect]:
    """A projection over a record the pack declares prints that record's members, so that record must declare members: a record
    without a members table binds to nothing. A record the pack does not declare is left to the reference checks."""
    defects: list[Defect] = []
    for row in projections:
        record = row.values.get("record")
        if (
            not isinstance(record, str)
            or record not in declared_records
            or record in pack_members
        ):
            continue
        defects.append(
            schema_defect(
                f"{row.origin} names record '{record}' in 'record', which the pack declares without members",
                "a projection prints the members of its record, and a record without a members table has none to print",
                f"give record '{record}' a [record.members] table, or name a record that declares members",
                origin=f"{row.origin} record {record} members",
            )
        )
    return defects


def check_section_cores(
    sections: tuple[TableRow, ...],
    projections: tuple[TableRow, ...],
    schemaless: Mapping[str, frozenset[str]],
) -> list[Defect]:
    """A section with no core prints its member with the field printer, which needs the member's schema. A member that the
    composition root registers with no schema needs a named core on its section; otherwise a render would raise on its value."""
    record_of = _record_of(projections)
    defects: list[Defect] = []
    for row in sections:
        if row.values.get("core"):
            continue
        projection = row.values.get("projection")
        pick = row.values.get("pick")
        record = record_of.get(projection) if isinstance(projection, str) else None
        if (
            record is None
            or not isinstance(pick, str)
            or pick not in schemaless.get(record, frozenset())
        ):
            continue
        defects.append(
            schema_defect(
                f"{row.origin} names '{pick}' in 'pick' and no 'core', but record '{record}' registers '{pick}' with no field schema",
                "a section with no core prints its member with the field printer, which needs the member's schema to print a value",
                f"name the core that prints '{pick}' in 'core', or give member '{pick}' of record '{record}' a field schema",
                origin=f"{row.origin} pick {pick} core",
            )
        )
    return defects


def _record_of(projections: tuple[TableRow, ...]) -> dict[str, str]:
    return {
        row.values["id"]: row.values["record"]
        for row in projections
        if isinstance(row.values.get("id"), str)
        and isinstance(row.values.get("record"), str)
    }


def _is_declared(
    row: TableRow, member_of: str, members: Mapping[str, frozenset[str]]
) -> bool:
    record = row.values.get(member_of)
    return isinstance(record, str) and record in members


def _names_of(value: Any, kind: str) -> tuple[str, ...]:
    if kind == "texts":
        return tuple(value)
    if isinstance(value, str):
        return (value,)
    return ()


def _unknown_reference(
    row: TableRow,
    key: str,
    name: str,
    targets: tuple[str, ...],
    declared: Mapping[str, frozenset[str]],
) -> list[Defect]:
    if any(name in declared.get(target, frozenset()) for target in targets):
        return []
    named = " or ".join(f"[[{target}]]" for target in targets)
    return [
        schema_defect(
            f"{row.origin} names '{name}' in '{key}', which no {named} row declares",
            "a flow row refers only to rows the pack declares, so a reference to an undeclared row has nothing to run",
            f"declare a {named} row with id '{name}', or name a declared id in '{key}' of {row.origin}",
            origin=f"{row.origin} {key} {name} reference",
        )
    ]


def _unregistered(
    row: TableRow, key: str, name: str, kind: str, vocabulary: Vocabulary
) -> list[Defect]:
    registered = vocabulary.names_of(kind)
    if name in registered:
        return []
    listed = (
        f"name a registered {kind}: {', '.join(sorted(registered))}"
        if registered
        else f"register the {kind} '{name}' at the composition root"
    )
    return [
        schema_defect(
            f"{row.origin} names {kind} '{name}' in '{key}', which the composition root does not register",
            "a name in a table cell is a function the composition root registers, so a name it does not register would never run",
            f"{listed}, or change '{key}' of {row.origin}",
            origin=f"{row.origin} {key} {name} {kind}",
        )
    ]


def _non_member(
    row: TableRow,
    key: str,
    name: str,
    member_of: str,
    members: Mapping[str, frozenset[str]],
) -> list[Defect]:
    record = row.values.get(member_of)
    if not isinstance(record, str):
        return []
    if name in members.get(record, frozenset()):
        return []
    return [
        schema_defect(
            f"{row.origin} names '{name}' in '{key}', which record '{record}' does not declare as a member",
            "a pick or a field of a row names a member of the record it reads, so a name that is not a member would read nothing",
            f"pick a member of record '{record}', or add '{name}' to its members",
            origin=f"{row.origin} {key} {name} member",
        )
    ]

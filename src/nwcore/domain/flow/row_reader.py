"""Reads the rows of one flow table against its grammar: each key by its column, the unknown keys, and the rows that repeat a key.

Every defect of the table is appended to the caller's list, in row order, so one pass names them all. A row keeps the values
it read; the cross-checks of row_checks read them too.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.domain.flow.schema_defect import schema_defect
from nwcore.domain.flow.table_row import TableRow


if TYPE_CHECKING:
    from nwcore.domain.flow.column import Column
    from nwcore.domain.flow.table_grammar import TableGrammar
    from nwcore.result.defect import Defect


def read_rows(
    grammar: TableGrammar, entries: Any, defects: list[Defect]
) -> tuple[TableRow, ...]:
    table = f"[[{grammar.name}]]"
    if not isinstance(entries, list):
        defects.append(
            schema_defect(
                f"{table} must be an array of tables",
                f"each {table} row is one declaration, and a value that is not an array of tables declares nothing",
                f"write each {table} as its own table header, one per declaration",
                origin=f"{table} not an array",
            )
        )
        return ()
    rows = []
    for index, entry in enumerate(entries, start=1):
        where = _where(table, index, entry)
        if not isinstance(entry, dict):
            defects.append(
                schema_defect(
                    f"{where} must be a table",
                    f"a {table} row declares its keys in a table of its own",
                    f"write {where} as a table with its named keys",
                    origin=f"{table} row {index} not a table",
                )
            )
            continue
        _unknown_keys(grammar, table, index, where, entry, defects)
        values: dict[str, Any] = {}
        for column in grammar.columns:
            ok, value = _read_column(entry, column, table, index, where, defects)
            if ok:
                values[column.name] = value
        rows.append(TableRow(table, where, index, values))
    _repeated_keys(grammar, table, rows, defects)
    return tuple(rows)


def _where(table: str, index: int, entry: Any) -> str:
    id_ = entry.get("id") if isinstance(entry, dict) else None
    if _is_text(id_):
        return f"{table} '{id_}'"
    return f"{table} row {index}"


def _unknown_keys(  # noqa: PLR0913, PLR0917 - the grammar, the table, its row, its place, the entry and the defects are the six inputs of one check
    grammar: TableGrammar,
    table: str,
    index: int,
    where: str,
    entry: dict[str, Any],
    defects: list[Defect],
) -> None:
    allowed = tuple(column.name for column in grammar.columns)
    pending = f"; {grammar.pending}" if grammar.pending else ""
    for key in entry:
        if key not in allowed:
            defects.append(
                schema_defect(
                    f"{where} has unknown key '{key}'; allowed keys: {', '.join(allowed)}",
                    f"{table} holds only its named keys, so a key outside them would be silently ignored{pending}",
                    f"remove the key '{key}' from {where}",
                    origin=f"{table} row {index} key {key}",
                )
            )


def _read_column(  # noqa: PLR0913, PLR0917 - the entry, its column, the table, its index, its place and the defects are the six inputs of one read
    entry: dict[str, Any],
    column: Column,
    table: str,
    index: int,
    where: str,
    defects: list[Defect],
) -> tuple[bool, Any]:
    key = column.name
    origin = f"{table} row {index} {key}"
    if key not in entry:
        if column.optional:
            return True, () if column.kind == "texts" else None
        defects.append(
            schema_defect(
                f"{where} needs '{key}'",
                f"a {table} row names its '{key}', and the flow reads the row through it",
                f"add '{key}' to {where}",
                origin=f"{origin} missing",
            )
        )
        return False, None
    value = entry[key]
    if column.kind == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return True, value
        return False, _expected(defects, where, key, table, origin, "an integer")
    if column.kind == "texts":
        if isinstance(value, list) and all(_is_text(item) for item in value):
            return True, tuple(value)
        return False, _expected(
            defects, where, key, table, origin, "a list of non-empty strings"
        )
    if not _is_text(value):
        return False, _expected(
            defects, where, key, table, origin, "a non-empty string"
        )
    if column.choices and value not in column.choices:
        defects.append(
            schema_defect(
                f"{where} has '{key}' '{value}'",
                f"'{key}' takes one of {', '.join(column.choices)}",
                f"set '{key}' of {where} to one of {', '.join(column.choices)}",
                origin=origin,
            )
        )
        return False, None
    return True, value


def _expected(  # noqa: PLR0913, PLR0917 - the defects, the place, the key, the table, the origin and the expected words are the six inputs of one defect
    defects: list[Defect],
    where: str,
    key: str,
    table: str,
    origin: str,
    expected: str,
) -> None:
    defects.append(
        schema_defect(
            f"{where} needs '{key}' to be {expected}",
            f"the flow reads '{key}' as {expected}, and any other value has no meaning in a {table} row",
            f"set '{key}' of {where} to {expected}",
            origin=origin,
        )
    )


def _repeated_keys(
    grammar: TableGrammar, table: str, rows: list[TableRow], defects: list[Defect]
) -> None:
    if not grammar.keys:
        return
    named = " and ".join(grammar.keys)
    seen: set[tuple[Any, ...]] = set()
    for row in rows:
        if not all(key in row.values for key in grammar.keys):
            continue
        shown = tuple(row.values[key] for key in grammar.keys)
        if shown in seen:
            defects.append(
                schema_defect(
                    f"{row.origin} repeats the {named} {_shown(shown)} of an earlier {table} row",
                    f"a {table} row is named by its {named}, and two rows with one {named} cannot both be the row the flow runs",
                    f"give {row.origin} its own {named}",
                    origin=f"{table} row {row.index} repeats {named}",
                )
            )
        seen.add(shown)


def _shown(values: tuple[Any, ...]) -> str:
    return " / ".join(str(value) for value in values)


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""

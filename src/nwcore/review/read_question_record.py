"""Reads one table of questions.toml into a record type, collecting every column defect in one pass.

The record type declares its columns (see QuestionRow): the column set is closed, a column with no default is required,
a parsed column takes exactly one of the values its parser accepts, and a gate column takes "ID:yes". A table that does not
fit is a refusal naming each defect with WHAT, WHY and HOW; nothing is defaulted. Pure: the decoded table goes in, the
record comes out.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping
from dataclasses import MISSING, fields
from typing import Any

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal


_GATE_SUFFIX = ":yes"


def read_question_record(
    record_type: type, table: Any, where: str
) -> Built[Any] | Refused:
    if not isinstance(table, Mapping):
        return _refuse_all([_not_a_table(record_type, where)])
    declared = {
        _column(declaration): declaration for declaration in fields(record_type)
    }
    defects: list[Defect] = [
        _unknown_column(record_type, where, key) for key in table if key not in declared
    ]
    values: dict[str, Any] = {}
    for column, declaration in declared.items():
        if column not in table:
            if declaration.default is MISSING:
                defects.append(_missing_column(record_type, where, column))
            continue
        parsed = _parse(record_type, where, column, declaration, table[column])
        if isinstance(parsed, Defect):
            defects.append(parsed)
        else:
            values[declaration.name] = parsed
    if defects:
        return _refuse_all(defects)
    return Built(record_type(**values))


def _column(declaration) -> str:
    return declaration.metadata.get("column", declaration.name)


def _parse(
    record_type: type, where: str, column: str, declaration, raw: Any
) -> Any | Defect:
    if declaration.metadata.get("gate"):
        return _gate(record_type, where, column, raw)
    parser = declaration.metadata.get("parse")
    if parser is None:
        return (
            raw if isinstance(raw, str) else _not_text(record_type, where, column, raw)
        )
    try:
        return parser(raw)
    except (ValueError, TypeError):
        return _not_in_set(record_type, where, column, raw, declaration)


def _gate(record_type: type, where: str, column: str, raw: Any) -> str | Defect:
    if (
        not isinstance(raw, str)
        or not raw.endswith(_GATE_SUFFIX)
        or len(raw) == len(_GATE_SUFFIX)
    ):
        return Defect(
            what=f"{where} has the gate '{raw}' in column '{column}' that is not 'ID:yes'",
            why=f"a {record_type.__name__} is asked only after the row named by its gate is answered yes, so the gate has that form",
            how=f"write the gate as the id of the row followed by ':yes', for example 'ID-1:yes', in {where}",
            origin=f"gate:{where}:{column}",
        )
    return raw[: -len(_GATE_SUFFIX)]


def _not_in_set(
    record_type: type, where: str, column: str, raw: Any, declaration
) -> Defect:
    parser = declaration.metadata["parse"]
    if isinstance(parser, type) and issubclass(parser, enum.Enum):
        allowed = ", ".join(member.value for member in parser)
    else:
        allowed = declaration.metadata.get("allowed", "a value the column documents")
    return Defect(
        what=f"{where} has '{raw}' in column '{column}', which is not one of the allowed values",
        why=f"a {record_type.__name__} column takes one value of a closed set, so a reader and a renderer agree on its meaning",
        how=f"set '{column}' in {where} to one of: {allowed}",
        origin=f"value:{where}:{column}",
    )


def _not_text(record_type: type, where: str, column: str, raw: Any) -> Defect:
    return Defect(
        what=f"{where} has a {type(raw).__name__} in column '{column}' where text is required",
        why=f"a {record_type.__name__} text column holds one string the reader prints unchanged",
        how=f"write '{column}' in {where} as a quoted string",
        origin=f"type:{where}:{column}",
    )


def _unknown_column(record_type: type, where: str, key: str) -> Defect:
    return Defect(
        what=f"{where} has the column '{key}', which a {record_type.__name__} does not declare",
        why="the column set is closed: an unknown column is a typo, or a column of a later slice that the reader cannot yet bind",
        how=f"remove '{key}' from {where}, or declare it as a field of {record_type.__name__} first",
        origin=f"unknown:{where}:{key}",
    )


def _missing_column(record_type: type, where: str, column: str) -> Defect:
    return Defect(
        what=f"{where} has no '{column}' column",
        why=f"every {record_type.__name__} needs '{column}' to be answered, asked and printed, and nothing is defaulted",
        how=f"add '{column}' to {where} in src/nwcore/review/questions.toml",
        origin=f"missing:{where}:{column}",
    )


def _not_a_table(record_type: type, where: str) -> Defect:
    return Defect(
        what=f"{where} is not a table",
        why=f"each {record_type.__name__} is one TOML table with its columns",
        how=f"write {where} as a [[...]] table in src/nwcore/review/questions.toml",
        origin=f"table:{where}",
    )


def _refuse_all(defects: list[Defect]) -> Refused:
    return Refused(Refusal(defects[0], tuple(defects[1:])))

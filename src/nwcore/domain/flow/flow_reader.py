"""Reads one api = 2 flow pack from its bytes: every defect of the pack in one refusal, or the Flow when there is none.

The reader is pure. It takes the bytes of the entry file, the source path they came from (named in the refusal), the kind
registry the steps use, and the closed vocabulary the composition root registers. It reads no other file. A pack the
composition root has already decoded (a generated module of the pack's tables) is read by read_flow_tables, with the same
checks and the same refusal.

The api = 1 tables (steps, [[template]], [[document]], [[role]], [[cycle]], [[check]], [[judge]], [reads]) are read by the readers
the legacy form uses, unchanged. The reader adds the api = 2 tables of domain/flow/grammar.py and the [[record]] schemas. A
defect of one table never stops another table from being read, so the refusal lists them all. The only early exits are a file
that is not TOML and a file that declares another api form, since neither has tables to read.
"""

from __future__ import annotations

import tomllib
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from nwcore.domain.flow.declared_names import (
    declared_ids,
    ids_in_order,
    members_by_record,
)
from nwcore.domain.flow.flow import Flow
from nwcore.domain.flow.grammar import FLOW_TABLE_KEYS, FLOW_TABLES, RECEIPT, REFUSAL
from nwcore.domain.flow.judge_registration import judge_registration_defects
from nwcore.domain.flow.receipt_checks import check_receipt_rows
from nwcore.domain.flow.record_reader import read_records
from nwcore.domain.flow.refusal_wording import check_refusal_wording
from nwcore.domain.flow.row_checks import (
    check_projection_records,
    check_references,
    check_section_cores,
    check_section_picks,
)
from nwcore.domain.flow.row_reader import read_rows
from nwcore.domain.flow.schema_defect import schema_defect
from nwcore.domain.flow.step_rows import read_step_rows
from nwcore.mode.api_tables import ApiTables, read_api_tables
from nwcore.mode.judge_tables import read_judge_tables
from nwcore.mode.key_sets import API_TOP_KEYS, API_VERSION_KEY, TOP_KEYS
from nwcore.mode.workflow_rules import check_workflow_rules
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.remedy import Remedy


if TYPE_CHECKING:
    from nwcore.domain.flow.table_grammar import TableGrammar
    from nwcore.domain.flow.table_row import TableRow
    from nwcore.domain.flow.vocabulary import Vocabulary
    from nwcore.mode.api_form import ApiForm
    from nwcore.mode.kind_registry import KindRegistry
    from nwcore.mode.step_spec import StepSpec


FLOW_API = 2
FLOW_TOP_KEYS = TOP_KEYS | {API_VERSION_KEY} | API_TOP_KEYS | FLOW_TABLE_KEYS


def read_flow(
    raw: bytes,
    source_path: str,
    registry: KindRegistry,
    vocabulary: Vocabulary,
) -> Built[Flow] | Refused:
    top = _toml(raw, source_path)
    if isinstance(top, Refused):
        return top
    return read_flow_tables(top, source_path, registry, vocabulary)


def read_flow_tables(
    top: dict[str, Any],
    source_path: str,
    registry: KindRegistry,
    vocabulary: Vocabulary,
) -> Built[Flow] | Refused:
    version = _api_defect(top)
    if version is not None:
        return checked(None, [version])
    defects: list[Defect] = []
    _unknown_top_keys(top, defects)
    steps, forms = _steps(top, registry, defects)
    api = _api_tables(top, defects)
    checks, judges = _judge_tables(top, defects)
    defects.extend(judge_registration_defects(top, vocabulary))
    records = read_records(top.get("record", []), defects)
    rows = {grammar.name: _rows_of(grammar, top, defects) for grammar in FLOW_TABLES}
    check_refusal_wording(rows[REFUSAL.name], defects)
    declared = declared_ids(top)
    members = _record_members(top, vocabulary)
    for grammar in FLOW_TABLES:
        defects.extend(
            check_references(grammar, rows[grammar.name], declared, members, vocabulary)
        )
    defects.extend(
        check_projection_records(
            rows["projection"], declared["record"], members_by_record(top)
        )
    )
    defects.extend(check_section_picks(rows["section"], rows["projection"], members))
    defects.extend(
        check_section_cores(
            rows["section"],
            rows["projection"],
            _schemaless_members(vocabulary, declared),
        )
    )
    check_receipt_rows(rows[RECEIPT.name], records, defects)
    if defects:
        return checked(None, defects)
    return Built(
        Flow(
            steps=steps,
            tables=replace(api, steps=forms, checks=checks, judges=judges),
            records=records,
            refusals=_decls(REFUSAL, rows),
            verbs=_decls(_grammar("verb"), rows),
            admits=_decls(_grammar("admit"), rows),
            rules=_decls(_grammar("rule"), rows),
            recipes=_decls(_grammar("recipe"), rows),
            derivations=_decls(_grammar("derivation"), rows),
            projections=_decls(_grammar("projection"), rows),
            sections=_decls(_grammar("section"), rows),
            receipts=_decls(_grammar("receipt"), rows),
        )
    )


def _toml(raw: bytes, source_path: str) -> dict[str, Any] | Refused:
    try:
        return tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return checked(
            None,
            [
                schema_defect(
                    f"{source_path} cannot be read as TOML: {error}",
                    "the flow reader reads a pack as TOML text, and text that is not TOML declares nothing",
                    "fix the TOML syntax at the position the message names",
                    origin=f"{source_path} toml",
                )
            ],
        )


def _record_members(
    top: dict[str, Any], vocabulary: Vocabulary
) -> dict[str, frozenset[str]]:
    """The members of each record: the pack's own [[record]] tables, then the records the composition root registers."""
    registered = {
        name: frozenset(members) for name, members in vocabulary.record_members.items()
    }
    return {**registered, **members_by_record(top)}


def _schemaless_members(
    vocabulary: Vocabulary, declared: dict[str, frozenset[str]]
) -> dict[str, frozenset[str]]:
    """The members the composition root registers with no field schema, for each record the pack does not declare itself."""
    return {
        name: members
        for name, members in vocabulary.unschemed_members.items()
        if name not in declared["record"]
    }


def _api_defect(top: dict[str, Any]) -> Defect | None:
    if API_VERSION_KEY in top:
        value = top[API_VERSION_KEY]
        if isinstance(value, int) and not isinstance(value, bool) and value == FLOW_API:
            return None
        what = f"the schema declares api = {value}; the flow reader reads api = {FLOW_API} only"
    else:
        what = f"the schema declares no api; a flow pack declares api = {FLOW_API}"
    return Defect(
        f"schema is invalid: {what}",
        "the legacy reader reads api = 1 and keeps its bytes, and the flow reader reads api = 2; a file of another form is read by neither",
        f"set api = {FLOW_API} at the top of the flow pack",
        origin="top level api",
        remedy=Remedy("top level", API_VERSION_KEY, str(FLOW_API)),
    )


def _unknown_top_keys(top: dict[str, Any], defects: list[Defect]) -> None:
    for key in top:
        if key not in FLOW_TOP_KEYS:
            defects.append(
                schema_defect(
                    f"the schema has unknown key '{key}'; allowed keys: {', '.join(sorted(FLOW_TOP_KEYS))}",
                    "the schema holds only its named tables, so a key outside them would be silently ignored",
                    f"remove '{key}' from the flow pack",
                    origin=f"top level key {key}",
                )
            )


def _steps(
    top: dict[str, Any], registry: KindRegistry, defects: list[Defect]
) -> tuple[tuple[StepSpec, ...], tuple[tuple[str, ApiForm], ...]]:
    entries = top.get("step", [])
    if not isinstance(entries, list):
        defects.append(
            schema_defect(
                "[[step]] must be an array of tables",
                "each [[step]] row is one step, and a value that is not an array of tables declares no step",
                "write each [[step]] as its own table header, one per step",
                origin="[[step]] not an array",
            )
        )
        return (), ()
    rows = read_step_rows(entries, registry)
    if isinstance(rows, Refused):
        defects.extend(rows.defects)
        return (), ()
    steps, forms = rows.value
    checked_steps = check_workflow_rules(steps)
    if isinstance(checked_steps, Refused):
        defects.extend(checked_steps.defects)
        return (), ()
    return checked_steps.value, forms


def _api_tables(top: dict[str, Any], defects: list[Defect]) -> ApiTables:
    outcome = read_api_tables(top)
    if isinstance(outcome, Refused):
        defects.extend(outcome.defects)
        return ApiTables()
    return outcome.value


def _judge_tables(
    top: dict[str, Any], defects: list[Defect]
) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    judged = read_judge_tables(top, ids_in_order(top, "step"))
    if isinstance(judged, Refused):
        defects.extend(judged.defects)
        return (), ()
    return judged.value


def _rows_of(
    grammar: TableGrammar, top: dict[str, Any], defects: list[Defect]
) -> tuple[TableRow, ...]:
    return read_rows(grammar, top.get(grammar.name, []), defects)


def _decls(
    grammar: TableGrammar, rows: dict[str, tuple[TableRow, ...]]
) -> tuple[Any, ...]:
    return tuple(
        grammar.decl(
            **{column.name: row.values[column.name] for column in grammar.columns}
        )
        for row in rows[grammar.name]
    )


def _grammar(name: str) -> TableGrammar:
    return next(grammar for grammar in FLOW_TABLES if grammar.name == name)

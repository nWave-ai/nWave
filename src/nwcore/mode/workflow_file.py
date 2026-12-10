"""Reads a legacy workflow file: its bytes and the source path they came from, into its steps in file order.

The legacy reader's order is kept: the TOML decode, the top-level keys, the step list, then each step table in file
order; within a step, its field tables are declared before its own keys are read, and a field's keys are read before
its declaration is checked. The first defect met is the refusal.

The OS read and the retired-schema check are not here: the legacy reader does both before this file is read (ADR 8.1).
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from nwcore.mode.api_remedy import with_api_remedy
from nwcore.mode.api_tables import ApiTables, read_api_tables
from nwcore.mode.field_reading import FieldReading
from nwcore.mode.field_rules import declare_field
from nwcore.mode.judge_tables import read_judge_tables
from nwcore.mode.key_sets import (
    API_JUDGE_TABLE_KEYS,
    API_STEP_KEYS,
    API_TOP_KEYS,
    API_VERSION_KEY,
    FIELD_KEYS,
    RESERVED_FIELD_NAMES,
    STEP_KEYS,
    TOP_KEYS,
)
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.mode.step_reading import StepReading
from nwcore.mode.step_rules import declare_step
from nwcore.mode.toml_values import (
    phrase_of,
    read_csv,
    read_flag,
    read_number,
    read_only_keys,
    read_optional_text,
    read_sizes,
    read_tables,
    read_text,
    read_texts,
)
from nwcore.mode.workflow_rules import check_workflow_rules
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.sizes.size import Size
    from nwcore.mode.api_form import ApiForm
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.kind_registry import KindRegistry
    from nwcore.mode.step_spec import StepSpec

Read = Callable[[], Built[Any] | Refused]


def _without_judge_tables(table: dict[str, Any], declared: bool) -> dict[str, Any]:
    """Under api = 1 the judge tables are read by read_judge_tables, so the top-level key check does not see them. The
    allowed-keys line of a refusal is then the declared set, and a legacy file keeps its check table refused as before."""
    if not declared:
        return table
    return {
        key: value for key, value in table.items() if key not in API_JUDGE_TABLE_KEYS
    }


def read_workflow_file(
    raw: bytes, source_path: str, registry: KindRegistry
) -> Built[tuple[tuple[StepSpec, ...], ApiTables]] | Refused:
    table = _toml_table(raw, source_path)
    if isinstance(table, Refused):
        return table
    declared = _declared_api(table.value)
    if isinstance(declared, Refused):
        return declared
    top_keys = (
        TOP_KEYS | {API_VERSION_KEY} | API_TOP_KEYS if declared.value else TOP_KEYS
    )
    top = read_only_keys(
        _without_judge_tables(table.value, declared.value), top_keys, "the schema"
    )
    if isinstance(top, Refused):
        return top
    entries = table.value.get("step")
    if not isinstance(entries, list) or not entries:
        return legacy_refusal("the schema needs at least one [[step]] table")
    steps = read_steps(entries, registry, declared.value)
    if isinstance(steps, Refused):
        return steps
    checked = check_workflow_rules(steps.value)
    if isinstance(checked, Refused):
        return checked
    tables = read_api_tables(table.value) if declared.value else Built(ApiTables())
    if isinstance(tables, Refused):
        return tables
    forms = read_step_forms(entries, declared.value)
    if isinstance(forms, Refused):
        return forms
    judged = (
        read_judge_tables(table.value, tuple(step.id for step in checked.value))
        if declared.value
        else Built(((), ()))
    )
    if isinstance(judged, Refused):
        return judged
    checks, judges = judged.value
    return Built(
        (
            checked.value,
            replace(tables.value, steps=forms.value, checks=checks, judges=judges),
        )
    )


def _declared_api(table: dict[str, Any]) -> Built[bool] | Refused:
    """Whether the workflow declares the api = 1 form; any other declared version is refused with its own words."""
    if API_VERSION_KEY not in table:
        return Built(False)
    version = table[API_VERSION_KEY]
    if isinstance(version, int) and not isinstance(version, bool) and version == 1:
        return Built(True)
    return with_api_remedy(
        legacy_refusal(
            f"the schema declares api = {version}; this engine reads api = 1 only"
        ),
        "top level",
        "api",
        "1",
    )


def _toml_table(raw: bytes, source_path: str) -> Built[dict[str, Any]] | Refused:
    try:
        return Built(tomllib.loads(raw.decode("utf-8")))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return legacy_refusal(f"{source_path} cannot be read as TOML: {error}")


def read_steps(
    entries: list[Any], registry: KindRegistry, declared: bool
) -> Built[tuple[StepSpec, ...]] | Refused:
    steps: list[StepSpec] = []
    for entry in entries:
        step = _read_step(entry, registry, declared)
        if isinstance(step, Refused):
            return step
        steps.append(step.value)
    return Built(tuple(steps))


def read_step_values(entry: dict[str, Any]) -> Built[dict[str, Any]] | Refused:
    """The values of one [[step]] table, read as the legacy reader reads them: the first defect of its values."""
    return _collect(_step_reads(entry))


def _read_step(
    entry: Any, registry: KindRegistry, declared: bool
) -> Built[StepSpec] | Refused:
    step_keys = STEP_KEYS | API_STEP_KEYS if declared else STEP_KEYS
    keys = read_only_keys(entry, step_keys, "a [[step]] table")
    if isinstance(keys, Refused):
        return keys
    tables = read_tables(entry, "field")
    if isinstance(tables, Refused):
        return tables
    fields = _read_fields(tables.value, registry)
    if isinstance(fields, Refused):
        return fields
    values = read_step_values(entry)
    if isinstance(values, Refused):
        return values
    return declare_step(StepReading(fields=fields.value, **values.value))


def read_api_form(entry: dict[str, Any]) -> Built[ApiForm] | Refused:
    from nwcore.mode.api_form import ApiForm

    values = _collect(
        [
            (
                "produces",
                lambda: with_api_remedy(
                    read_texts(entry, "produces"),
                    "[[step]]",
                    "produces",
                    "a list of strings",
                ),
            ),
            (
                "completion",
                lambda: with_api_remedy(
                    read_optional_text(entry, "completion"),
                    "[[step]]",
                    "completion",
                    "a non-empty string",
                ),
            ),
            (
                "stale",
                lambda: with_api_remedy(
                    read_optional_text(entry, "stale"),
                    "[[step]]",
                    "stale",
                    "a non-empty string",
                ),
            ),
            (
                "template",
                lambda: with_api_remedy(
                    read_optional_text(entry, "template"),
                    "[[step]]",
                    "template",
                    "a non-empty string",
                ),
            ),
            (
                "display",
                lambda: with_api_remedy(
                    read_optional_text(entry, "display"),
                    "[[step]]",
                    "display",
                    "a non-empty string",
                ),
            ),
        ]
    )
    if isinstance(values, Refused):
        return values
    return Built(ApiForm(**values.value))


def read_step_forms(
    entries: list[Any], declared: bool
) -> Built[tuple[tuple[str, ApiForm], ...]] | Refused:
    if not declared:
        return Built(())
    forms: list[tuple[str, ApiForm]] = []
    for entry in entries:
        form = read_api_form(entry)
        if isinstance(form, Refused):
            return form
        forms.append((entry["id"], form.value))
    return Built(tuple(forms))


def _read_fields(
    tables: list[Any], registry: KindRegistry
) -> Built[tuple[FieldSpec, ...]] | Refused:
    fields: list[FieldSpec] = []
    for table in tables:
        declared = read_field_declaration(table, registry)
        if isinstance(declared, Refused):
            return declared
        fields.append(declared.value)
    return Built(tuple(fields))


def read_field_declaration(
    entry: Any, registry: KindRegistry
) -> Built[FieldSpec] | Refused:
    """One [[step.field]] table, read and declared: its first defect is the table's defect."""
    reading = _read_field(entry, registry)
    if isinstance(reading, Refused):
        return reading
    return declare_field(reading.value)


def _read_field(entry: Any, registry: KindRegistry) -> Built[FieldReading] | Refused:
    keys = read_only_keys(entry, FIELD_KEYS, "a [[step.field]] table")
    if isinstance(keys, Refused):
        return keys
    name = read_text(entry, "name")
    if isinstance(name, Refused):
        return name
    if name.value in RESERVED_FIELD_NAMES:
        return legacy_refusal(
            f"field name '{name.value}' is reserved for the command line; choose another name"
        )
    kind_name = read_text(entry, "kind")
    if isinstance(kind_name, Refused):
        return kind_name
    kind = registry.lookup(kind_name.value)
    if kind is None:
        return legacy_refusal(
            f"field kind '{kind_name.value}' is unknown; use {phrase_of(registry.names)}"
        )
    values = _collect(_field_reads(entry))
    if isinstance(values, Refused):
        return values
    return Built(FieldReading(name=name.value, kind=kind, **values.value))


def _collect(reads: Sequence[tuple[str, Read]]) -> Built[dict[str, Any]] | Refused:
    values: dict[str, Any] = {}
    for attribute, read in reads:
        outcome = read()
        if isinstance(outcome, Refused):
            return outcome
        values[attribute] = outcome.value
    return Built(values)


def _sizes_or_empty(
    outcome: Built[tuple[Size, ...] | None] | Refused,
) -> Built[tuple[Size, ...]] | Refused:
    if isinstance(outcome, Refused):
        return outcome
    return Built(outcome.value or ())


def _step_reads(entry: dict[str, Any]) -> list[tuple[str, Read]]:
    return [
        ("id", lambda: read_text(entry, "id")),
        ("title", lambda: read_text(entry, "title")),
        ("help", lambda: read_text(entry, "help")),
        ("needs", lambda: read_texts(entry, "needs")),
        ("repeat", lambda: read_flag(entry, "repeat", False)),
        ("replay", lambda: read_flag(entry, "replay", False)),
        ("verdict", lambda: read_flag(entry, "verdict", False)),
        ("prereview", lambda: read_flag(entry, "prereview", False)),
        ("skills", lambda: read_texts(entry, "skills")),
        ("sizes", lambda: read_sizes(entry, "sizes")),
        ("sizes_key", lambda: read_optional_text(entry, "sizes_key")),
        ("pauses", lambda: _sizes_or_empty(read_sizes(entry, "pauses"))),
    ]


def _field_reads(entry: dict[str, Any]) -> list[tuple[str, Read]]:
    return [
        ("help", lambda: read_text(entry, "help")),
        ("required", lambda: read_flag(entry, "required", True)),
        ("choices", lambda: read_texts(entry, "choices")),
        ("min_items", lambda: read_number(entry, "min_items")),
        ("max_items", lambda: read_number(entry, "max_items")),
        ("min_chars", lambda: read_number(entry, "min_chars")),
        ("expect", lambda: read_optional_text(entry, "expect")),
        ("covers", lambda: read_optional_text(entry, "covers")),
        ("covers_sentences", lambda: read_optional_text(entry, "covers_sentences")),
        ("cross_with", lambda: read_optional_text(entry, "cross_with")),
        ("categories", lambda: read_texts(entry, "categories")),
        ("needs_ids", lambda: read_optional_text(entry, "needs_ids")),
        ("prefix_ids", lambda: read_flag(entry, "prefix_ids", False)),
        ("ids", lambda: read_csv(entry, "ids")),
        ("evidence_chars", lambda: read_number(entry, "evidence_chars")),
        ("decides", lambda: read_optional_text(entry, "decides")),
        ("contract", lambda: read_optional_text(entry, "contract")),
        ("locator_ids", lambda: read_csv(entry, "locator_ids")),
        ("verifies", lambda: read_csv(entry, "verifies")),
        ("after_craft", lambda: read_flag(entry, "after_craft", False)),
        ("runs_on", lambda: read_optional_text(entry, "runs_on")),
        ("generated", lambda: read_flag(entry, "generated", False)),
        ("predicted_by", lambda: read_optional_text(entry, "predicted_by")),
        ("decided_by", lambda: read_optional_text(entry, "decided_by")),
        ("checked_claims", lambda: read_flag(entry, "checked_claims", False)),
        ("review", lambda: read_flag(entry, "review", False)),
        ("must_fail", lambda: read_csv(entry, "must_fail")),
        ("names_tests", lambda: read_flag(entry, "names_tests", False)),
        ("compare_baseline", lambda: read_flag(entry, "compare_baseline", False)),
        ("fallback", lambda: read_optional_text(entry, "fallback")),
        ("verify", lambda: read_optional_text(entry, "verify")),
        ("rows", lambda: read_optional_text(entry, "rows")),
        ("report", lambda: read_optional_text(entry, "report")),
        ("bound", lambda: read_optional_text(entry, "bound")),
        (
            "required_sizes",
            lambda: _sizes_or_empty(read_sizes(entry, "required_sizes")),
        ),
    ]

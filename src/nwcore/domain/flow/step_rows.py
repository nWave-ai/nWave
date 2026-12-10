"""Reads the [[step]] rows of an api = 2 flow pack: every row is read, and within each row every part of it is read.

A row has independent parts: its keys, each of its [[step.field]] tables, its values and its api form. Each part declares its
own first defect, and no part stops another, so a step with two bad fields names both, and a bad form is named beside a bad
field. The step is declared only when every part of its row is clean: a declaration over a part that failed would rest on
incomplete values, so it does not run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.mode.key_sets import API_STEP_KEYS, STEP_KEYS
from nwcore.mode.step_reading import StepReading
from nwcore.mode.step_rules import declare_step
from nwcore.mode.toml_values import read_only_keys, read_tables
from nwcore.mode.workflow_file import (
    read_api_form,
    read_field_declaration,
    read_step_values,
)
from nwcore.result.checks import checked
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.mode.api_form import ApiForm
    from nwcore.mode.kind_registry import KindRegistry
    from nwcore.mode.step_spec import StepSpec
    from nwcore.result.defect import Defect


def read_step_rows(
    entries: list[Any], registry: KindRegistry
) -> Built[tuple[tuple[StepSpec, ...], tuple[tuple[str, ApiForm], ...]]] | Refused:
    steps: list[StepSpec] = []
    forms: list[tuple[str, ApiForm]] = []
    defects: list[Defect] = []
    for entry in entries:
        row = _read_row(entry, registry)
        if isinstance(row, Refused):
            defects.extend(row.defects)
            continue
        step, form = row.value
        steps.append(step)
        forms.append((step.id, form))
    if defects:
        return checked(None, defects)
    return Built((tuple(steps), tuple(forms)))


def _read_row(
    entry: Any, registry: KindRegistry
) -> Built[tuple[StepSpec, ApiForm]] | Refused:
    if not isinstance(entry, dict):
        return read_only_keys(entry, STEP_KEYS | API_STEP_KEYS, "a [[step]] table")
    keys = read_only_keys(entry, STEP_KEYS | API_STEP_KEYS, "a [[step]] table")
    tables = read_tables(entry, "field")
    fields = (
        [read_field_declaration(table, registry) for table in tables.value]
        if isinstance(tables, Built)
        else []
    )
    values = read_step_values(entry)
    form = read_api_form(entry)
    outcomes = [keys, tables, *fields, values, form]
    defects = [
        defect
        for outcome in outcomes
        if isinstance(outcome, Refused)
        for defect in outcome.defects
    ]
    if defects:
        return checked(None, defects)
    declared = declare_step(
        StepReading(fields=tuple(field.value for field in fields), **values.value)
    )
    if isinstance(declared, Refused):
        return declared
    return Built((declared.value, form.value))

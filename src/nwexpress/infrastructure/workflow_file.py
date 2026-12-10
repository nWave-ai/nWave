"""Reads the workflow file once into the engine Mode: the one workflow value every verb that reads it answers from.

A flow whose [[judge]] ids differ from the judge functions of the tool is refused here, so every verb that reads the flow
refuses it the same way. The sizes a step takes from a configuration key are filled in here, from the size rule the
project declares, so every verb that reads the flow sees the same sizes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.engine_outcome import unwrap
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.judges_module import judges_of_tool
from nwexpress.infrastructure.toml_schema_reader import TomlSchemaReader


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.sizes.size_rules import SizeRules
    from nwcore.mode import Mode


def read_workflow_bytes(path: Path, rules: SizeRules) -> tuple[bytes, Mode]:
    """The bytes of the workflow file, read once, and the mode they decode to with the sizes the rule declares."""
    reader = TomlSchemaReader()
    content = reader.load(path)
    mode = checked_mode(reader.read_mode(content, path))
    return content, mode.resolved(rules)


def read_workflow(path: Path, rules: SizeRules) -> Mode:
    """The workflow of the file: its bytes are read once and decoded once, by the engine mode."""
    return read_workflow_bytes(path, rules)[1]


def checked_mode(mode: Mode) -> Mode:
    """The mode, once its judge ids and the judge functions of the tool agree; a disagreement refuses the flow."""
    from nwcore.mode.judge_names import judge_name_refusal

    unwrap(
        judge_name_refusal(
            frozenset(decl.id for decl in mode.api.judges),
            frozenset(judges_of_tool()),
        ),
        RefusalId.CONFIGURATION_MALFORMED,
    )
    return mode

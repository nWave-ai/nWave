"""The workflow of a workspace: the mode its schema file declares, with the parameters its templates tag, the copy of its template
files that init makes, and the refusal of a workflow file that cannot be read or does not parse. Every observation and read goes
through the ports."""

from __future__ import annotations

import shlex
import tomllib
from typing import TYPE_CHECKING

from nwcore.adapters.file_read import read_content, reason_of
from nwcore.cli.handoff_read import read_text
from nwcore.cli.workspace_layout import SCHEMA, TEMPLATE_WHY, TEMPLATES, WORKFLOW_WHY
from nwcore.cli.workspace_shape import kind_refusal, restore_how
from nwcore.mode.kind_registry import CORE_KINDS
from nwcore.mode.mode import Mode
from nwcore.mode.parameter_tags import with_parameter_tags
from nwcore.paths.local_path import local_path
from nwcore.ports.file_unavailable import FileUnavailable
from nwcore.ports.path_exists_port import PathKind
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.cli.effect_ports import EffectPorts


def open_mode(folder: Path, rerun: str, ports: EffectPorts) -> Built[Mode] | Refused:
    path = folder / SCHEMA
    if ports.path_exists.kind(str(path)) is not PathKind.FILE:
        return refuse(
            f"'{folder}' is not an initialised workspace",
            "every verb reads the workflow the workspace holds, and an uninitialised folder holds none",
            f"run init --schema FILE --workspace {shlex.quote(str(folder))} first",
        )
    read = read_content(ports.read_file, path)
    if isinstance(read, FileUnavailable):
        return refuse(
            f"the workflow file '{path}' cannot be read: {reason_of(read, path)}",
            WORKFLOW_WHY,
            restore_how(path, rerun),
        )
    loaded = load(read.data, str(path), folder / TEMPLATES, rerun, ports)
    if isinstance(loaded, Refused):
        return complete(loaded, path, rerun, restore_how(path, rerun))
    return loaded


def complete(
    refused: Refused, path: Path, rerun: str, how: str | None = None
) -> Refused:
    """A refusal of a workflow file as the person reads it: WHAT names the file, WHY is the reason the entry point reads the
    workflow, and the HOW is a step or a command to run. The engine's WHY for a schema defect speaks of records, so it is replaced."""
    first = refused.refusal.first
    what = first.what if str(path) in first.what else f"'{path}': {first.what}"
    return refuse(
        what, WORKFLOW_WHY, first.how or how or remedy_how(first.remedy, rerun)
    )


def remedy_how(remedy: object, rerun: str) -> str:
    """The HOW of a refusal that carries no command line: the key the defect names, then the command to run again."""
    if remedy is None:
        return f"correct the declaration named in WHAT in the workflow file, then run: {rerun}"
    return (
        f"in the workflow file, set {remedy.key} in {remedy.where} to {remedy.expected}; "  # type: ignore[attr-defined]
        f"then run: {rerun}"
    )


def declaration_how(raw: bytes, schema_path: Path, rerun: str) -> str | None:
    """The HOW of a workflow file whose template declares no file name: the template's id, the key, the steps that use it, and
    the file name to put there. None when the workflow file does not parse, or no template lacks a file name."""
    try:
        document = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    templates = document.get("template", [])
    declared = document.get("step", [])
    if not isinstance(templates, list) or not isinstance(declared, list):
        return None  # a shape the template and step tables cannot have: init refuses it, and this HOW names no table
    steps = [step for step in declared if isinstance(step, dict)]
    for table in templates:
        if not isinstance(table, dict):
            continue
        identifier = table.get("id")
        if not isinstance(identifier, str):
            continue
        if isinstance(table.get("file"), str) and table["file"].strip():
            continue
        users = [step.get("id") for step in steps if step.get("template") == identifier]
        used_by = f' (used by step "{users[0]}")' if users else ""
        return (
            f'in {schema_path}, in the [[template]] table with id = "{identifier}"{used_by}, '
            f'set file to a file name beside the workflow file, for example file = "{identifier}.tmpl"; '
            f"then run: {rerun}"
        )
    return None


def load(
    raw: bytes, source: str, template_folder: Path, rerun: str, ports: EffectPorts
) -> Built[Mode] | Refused:
    """The mode of a workflow file, with the parameters its template tags declare: the mode with the tags carries the fields and the
    kind of each tagged field, by its step. The template files it names are read through the ports from template_folder."""
    parsed = Mode.parse(raw, source, CORE_KINDS)
    if isinstance(parsed, Refused):
        return parsed
    texts: dict[str, str] = {}
    for template in parsed.value.api.templates:
        if template.file is None:
            continue
        path = template_folder / template.file
        wrong = kind_refusal(path, "file", rerun, ports)
        if wrong is not None:
            return wrong
        if ports.path_exists.kind(str(path)) is not PathKind.FILE:
            return refuse(
                f"template file '{template.file}' of template '{template.id}' is missing",
                "a step's parameters are the tags of its template, and the template file is read from the workflow folder",
                f"put the file '{template.file}' beside the workflow file, or correct the file name in its [[template]] table",
            )
        text = read_text(
            path,
            f"the template file '{path}' of template '{template.id}'",
            TEMPLATE_WHY,
            rerun,
            ports,
        )
        if isinstance(text, Refused):
            return text
        texts[template.id] = text.value
    mode = with_parameter_tags(parsed.value, texts)
    if isinstance(mode, Refused):
        return mode
    return Built(mode.value)


def template_copies(
    names: tuple[str, ...], source_folder: Path, ports: EffectPorts, rerun: str
) -> Built[tuple[tuple[str, bytes], ...]] | Refused:
    """The template files init copies, read before any write: a name must be a plain relative name inside the workflow folder.
    A declared name whose file the workflow folder does not hold is not copied (the prompt names it if a step needs it). A
    file that is there but cannot be read is the refusal of the copy, with the way to restore it: nothing is written yet."""
    copies: list[tuple[str, bytes]] = []
    for name in names:
        if not local_path(name):
            return refuse(
                f"template file '{name}' leaves its folder",
                "a template file is read from the workflow folder and copied into the workspace, so its name must be a plain relative name",
                "name the file beside the workflow file with a plain relative name, then run init again",
            )
        source = source_folder / name
        if ports.path_exists.kind(str(source)) is PathKind.FILE:
            read = read_content(ports.read_file, source)
            if isinstance(read, FileUnavailable):
                return refuse(
                    f"template file '{source}' cannot be read: {reason_of(read, source)}",
                    TEMPLATE_WHY,
                    restore_how(source, rerun),
                )
            copies.append((name, read.data))
    return Built(tuple(copies))

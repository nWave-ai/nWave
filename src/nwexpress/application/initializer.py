"""Creates a workspace: validates the schema, takes the kit snapshot, copies the schema in, opens an empty journal, exports the pre-feature baseline and writes the kit.

Every refusal happens before the workspace directory is created: the kit is decided from values first.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.application.kit_snapshot import KitInputs, KitSnapshot, is_source_file
from nwexpress.domain.fault import Fault
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.baseline_export import BaselineExport
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.kit_store import KitStore
from nwexpress.infrastructure.package_paths import PackagePaths
from nwexpress.infrastructure.skill_tree_reader import SkillTreeReader
from nwexpress.infrastructure.state_strategy import write_strategy
from nwexpress.infrastructure.toml_schema_reader import TomlSchemaReader
from nwexpress.infrastructure.workflow_file import checked_mode
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.mode import Mode
    from nwexpress.application.how_line import HowLine
    from nwexpress.infrastructure.workspace import Workspace


@dataclass(frozen=True)
class PreparedInit:
    """A checked schema and its kit, ready to write."""

    schema: Mode
    snapshot: KitSnapshot


def _undeclared_version(raw: bytes, schema: Path, init_how: str) -> Refusal:
    """The refusal of a schema whose first line names no version this tool knows: the line it must carry, then the command again."""
    first_line = raw.split(b"\n", 1)[0].decode("utf-8", "replace")
    known = ", ".join(LengthFloors.known_versions())
    return Refusal(
        refusal_id=RefusalId.PART_INVALID,
        what=f"schema {schema} declares no version this tool knows: its first line is '{first_line}'",
        why="the checks and the length floors of a delivery are those of the version the schema names, so a schema without a known version cannot be checked and no workspace is created for it",
        how=f"make the first line '# nwexpress schema vN:', N one of {known}, then re-run: {init_how}",
    )


def _schema_how(refusal: Refusal, schema: Path, init_how: str) -> str:
    """The HOW of a schema refusal: the api remedy in words, then the command to run again.

    A refusal with no remedy (every legacy refusal) keeps init's own HOW, unchanged.
    """
    remedy = refusal.remedy
    if remedy is None:
        return (
            init_how
            if refusal.how is None
            else f"{refusal.how}, then re-run: {init_how}"
        )
    target = f"{remedy.where} {remedy.key}" if remedy.key else remedy.where
    return f"in {schema}: set {target} to {remedy.expected}, then re-run: {init_how}"


class Initializer:
    def __init__(self, how: HowLine) -> None:
        self._how = how

    def prepare(  # noqa: PLR0913
        self,
        schema_source: Path,
        workspace: Workspace,
        *,
        skills_source: Path,
        commit: str | None,
        plugin: dict[str, str] | None = None,
        pack_files: dict[str, bytes] | None = None,
    ) -> PreparedInit:
        """Every refusal of init: checks the workspace, reads and kits the schema. Writes nothing."""
        init_how = self._how.command(
            "init",
            "--schema",
            str(schema_source),
            *self._how.run_args(),
        )
        if workspace.journal_path.exists():
            raise Refusal(
                refusal_id=RefusalId.ALREADY_EXISTS,
                what=f"workspace {workspace.directory} is already initialized",
                why="init opens the journal once; creating it again would discard the recorded work",
                how=self._how.command("status", *self._how.run_args()),
            )
        try:
            reader = TomlSchemaReader()
            raw = reader.load(schema_source)
            schema = checked_mode(reader.read_mode(raw, schema_source))
        except Refusal as refusal:
            raise (
                refusal
                if refusal.fault is Fault.RETIRED
                else refusal.with_how(_schema_how(refusal, schema_source, init_how))
            ) from None
        if LengthFloors.declared_by(raw) is None:
            raise _undeclared_version(raw, schema_source, init_how)
        try:
            snapshot = KitSnapshot.take(
                KitInputs(
                    skill_files=SkillTreeReader().read(skills_source),
                    schema_bytes=raw,
                    schema_skill_names=[
                        str(skill) for step in schema.steps for skill in step.skills
                    ],
                    template_files=SkillTreeReader().read(
                        PackagePaths.TEMPLATES, keep=lambda name: name.endswith(".tmpl")
                    ),
                    source_files=SkillTreeReader().read(
                        PackagePaths.SOURCE,
                        keep=lambda name: (
                            name.startswith("nwexpress/") and is_source_file(name)
                        ),
                    ),
                    commit=commit,
                    plugin=plugin,
                    pack_files=pack_files,
                )
            )
        except Refusal as refusal:
            raise refusal.with_how(init_how) from None
        return PreparedInit(schema=schema, snapshot=snapshot)

    def write(  # noqa: PLR0913
        self,
        prepared: PreparedInit,
        schema_source: Path,
        workspace: Workspace,
        root: Path,
        rev: str,
        *,
        mode: str | None,
        strategy: str,
    ) -> Mode:
        workspace.directory.mkdir(parents=True, exist_ok=True)
        workspace.state_directory.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(schema_source, workspace.schema_path)
        workspace.journal_path.touch()
        workspace.lock_path.touch()
        baseline = BaselineExport().create(root, rev)
        BaselineStore(workspace).write(baseline)
        KitStore(workspace).write(prepared.snapshot)
        if mode is not None:
            WorkspaceMode(workspace).write(mode)
        write_strategy(workspace, strategy)
        return prepared.schema

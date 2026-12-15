"""The init verb: a workspace created from a workflow file, which is the tool's own flow unless --schema names another, and the
template files that file names, copied beside it. Its reads and observations go through the ports, and so does every write: the
folders, the schema, the lock files, the handoff and the template copies."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.admission import BlindParse
from nwcore.cli.exit_report import ExitReport
from nwcore.cli.verbs.common import refused_report, usage_refusal
from nwcore.cli.workflow_open import complete, declaration_how, load, template_copies
from nwcore.cli.workspace_layout import (
    HANDOFF,
    HANDOFF_LOCK,
    JOURNAL_LOCK,
    SCHEMA,
    TEMPLATES,
)
from nwcore.cli.workspace_lock import write_facts
from nwcore.cli.workspace_shape import admit_writes, kind_refusal, rerun_line
from nwcore.engine.init_verb import init_plan
from nwcore.handoff.facts import Facts
from nwcore.ports.file_unavailable import FileUnavailable
from nwcore.ports.path_kind import PathKind
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from nwcore.cli.verb_context import VerbContext


def init_verb(context: VerbContext) -> ExitReport:
    parsed = BlindParse(context.tokens, reserved=("schema", "workspace"))
    schema = parsed.reserved.get("schema", context.flow_path)
    workspace = parsed.reserved.get("workspace")
    if parsed.step is not None or parsed.submission.problems or workspace is None:
        return usage_refusal("init", "--schema FILE --workspace DIR", context.program)
    folder = Path(workspace).absolute()
    ports = context.ports
    if ports.path_exists.kind(str(folder / SCHEMA)) not in (
        PathKind.ABSENT,
        PathKind.LINK,
    ):
        status_rerun = rerun_line(
            context.program, "status", ["--workspace", str(folder)]
        )
        wrong = kind_refusal(folder / SCHEMA, "file", status_rerun, ports)
        if wrong is not None:
            return refused_report(wrong, status_rerun)
        return ExitReport.refusal(
            f"the workspace '{workspace}' is already initialised",
            "a workspace holds one workflow, and a second init would replace its schema and templates",
            "name a new workspace folder for --workspace",
        )
    read = ports.read_file.read(schema)
    if isinstance(read, FileUnavailable):
        return ExitReport.refusal(
            f"the schema '{schema}' is not a file",
            "init reads the workflow file it is given and copies the template files beside it",
            "give the path of a workflow file with --schema",
        )
    schema_path = Path(schema)
    rerun = rerun_line(context.program, "init", context.tokens)
    loaded = load(read.data, str(schema_path), schema_path.parent, rerun, ports)
    if isinstance(loaded, Refused):
        return refused_report(
            complete(
                loaded,
                schema_path,
                rerun,
                declaration_how(read.data, schema_path, rerun),
            ),
            rerun,
        )
    mode = loaded.value
    plan = init_plan(mode)
    copies = template_copies(plan.template_files, schema_path.parent, ports, rerun)
    if isinstance(copies, Refused):
        return refused_report(copies, rerun)
    written = tuple(f"{TEMPLATES}/{name}" for name, _content in copies.value)
    admitted = admit_writes(
        folder,
        (SCHEMA, HANDOFF, f"{HANDOFF}.tmp", JOURNAL_LOCK, HANDOFF_LOCK, *written),
        (TEMPLATES,),
        rerun,
        ports,
    )
    if admitted is not None:
        return refused_report(admitted, rerun)
    writes = ports.workspace_write
    writes.create_folder(str(folder.parent), folder.name)
    writes.create_folder(str(folder), TEMPLATES)
    writes.write_plain(str(folder), SCHEMA, read.data)
    write_facts(folder, Facts.empty(), ports)
    # The two lock files are created with the workspace, so that no refused call later creates them: a lock is an empty file that
    # holds no state, and a verb that refuses a damaged workspace must leave its entries as they are.
    writes.touch(str(folder), JOURNAL_LOCK)
    writes.touch(str(folder), HANDOFF_LOCK)
    for name, content in copies.value:
        relative = f"{TEMPLATES}/{name}"
        writes.create_folder(str(folder), str(Path(relative).parent))
        writes.write_plain(str(folder), relative, content)
    return ExitReport.ok(
        f"initialized workspace {workspace} with steps: {', '.join(plan.step_ids)}\n"
    )

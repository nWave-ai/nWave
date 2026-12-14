"""The shell of `nwexpress prompt`: a mode that declares templates (api = 1) is bound by the nwcore prompt route; a legacy
mode keeps its shipped template, examine level and Jev consent, bound by the legacy prompt. The shell reads the request,
the workspace and the template files, and writes the mode only after every refusal has passed.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.engine.prompt_route import named_template_id, prompt_route
from nwcore.handoff.handoff_view import HandoffView
from nwcore.mode import RunMode
from nwcore.result.outcome import Refused
from nwexpress.application import review_questions, slice_command, slice_review
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure import prompt_inputs, slice_state
from nwexpress.infrastructure.invocation_line import InvocationLine
from nwexpress.infrastructure.package_paths import PackagePaths
from nwexpress.infrastructure.run_journal import run_journal
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from nwcore.mode import Mode
    from nwexpress.infrastructure.workspace import Workspace


def run_prompt(
    cli: object, arguments: object, workspace: Workspace, schema: Mode
) -> int:
    """Dispatches the prompt call: the api route for a mode with templates, the legacy prompt otherwise."""
    if schema.api.templates:
        return _run_api_prompt(cli, arguments, workspace, schema)
    return _run_legacy_prompt(cli, arguments, workspace, schema)


def _run_api_prompt(
    cli: object, arguments: object, workspace: Workspace, schema: Mode
) -> int:
    root = Path(arguments.root).resolve()
    cli._admit_root(root, "prompt", workspace)
    requested = _unwrap(RunMode.requested(arguments.mode))
    raw = prompt_inputs.request_text(arguments.request, cli._how)
    size = cli._declared_size(schema, workspace)
    per_slice = schema.size_rules.reviewed_per_slice(size)
    request = slice_review.request_for_slice(
        slice_review.slices_under_review(slice_state.read(workspace), per_slice), raw
    )
    cli._guard_hooks(root)
    recorded = WorkspaceMode(workspace).read()
    mode = _unwrap(RunMode.bind(recorded, requested))
    journal = run_journal(workspace).snapshot()
    handoff = HandoffView.fold(
        schema, cli._declared_size(schema, workspace), journal.records
    )
    templates = _named_template_texts(workspace, schema, handoff)
    outcome = prompt_route(schema, handoff, templates, request)
    if isinstance(outcome, Refused):
        first = outcome.refusal.first
        raise Refusal(
            refusal_id=RefusalId.PART_INVALID,
            what=first.what,
            why=first.why,
            how=first.how,
        )
    if mode != recorded:
        WorkspaceMode(workspace).write(mode)
    _print_proposal(cli, schema, workspace, raw)
    print(outcome.value, end="")
    return 0


def _named_template_texts(
    workspace: Workspace, schema: Mode, handoff: HandoffView
) -> dict[str, str]:
    """Reads only the template the next step names: a template of another step, or one no step names, is not read, so its
    absence cannot refuse this prompt."""
    template_id = named_template_id(schema, handoff)
    decl = next(
        (decl for decl in schema.api.templates if decl.id == template_id),
        None,
    )
    if decl is None or decl.file is None:
        return {}
    return {decl.id: _template_text(workspace, decl.file)}


def _template_text(workspace: Workspace, name: str) -> str:
    path = workspace.directory / "templates" / name
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the template {name} cannot be read from {path}: {error}",
            why="the prompt of this mode binds the template its step names, and the workspace holds a copy of each template file its workflow names",
            how=f"re-run init from the folder that holds the workflow file, so that its template files are copied: nwexpress init --schema <schema.toml> --feature {workspace.directory.name} --repo-root <repository root>",
        ) from None


def _unwrap(outcome: object) -> object:
    from nwexpress.domain.engine_outcome import unwrap
    from nwexpress.domain.refusal_id import RefusalId

    return unwrap(outcome, RefusalId.PART_INVALID)


def _run_legacy_prompt(
    cli: object, arguments: object, workspace: Workspace, schema: Mode
) -> int:
    from nwexpress.application.prompt import Prompt
    from nwexpress.infrastructure.examine_level_binding import ExamineLevelBinding
    from nwexpress.infrastructure.template_manifest_reader import (
        read_template_manifest,
    )

    template = prompt_inputs.template_file(arguments, workspace, cli._how)
    root = Path(arguments.root).resolve()
    cli._admit_root(root, "prompt", workspace)
    consent = prompt_inputs.consent_of(arguments.jev, root)
    # A schema with a prompt of its own has no examination: its level is neither resolved, bound, recorded nor printed.
    own_prompt = (
        LengthFloors.declared_version(workspace.schema_path.read_bytes())
        in read_template_manifest(PackagePaths.MANIFEST).prompts
    )
    examine = (
        None
        if own_prompt
        else ExamineLevelBinding(workspace.examine_level_path).bound_to(
            prompt_inputs.examine_level_of(root)
        )
    )
    requested = _unwrap(RunMode.requested(arguments.mode))
    raw = prompt_inputs.request_text(arguments.request, cli._how)
    size = cli._declared_size(schema, workspace)
    per_slice = schema.size_rules.reviewed_per_slice(size)
    request = slice_review.request_for_slice(
        slice_review.slices_under_review(slice_state.read(workspace), per_slice), raw
    )
    cli._guard_hooks(root)
    recorded = WorkspaceMode(workspace).read()
    mode = _unwrap(RunMode.bind(recorded, requested))
    prompt = Prompt(template, InvocationLine().text())
    text = prompt.render(
        root=root,
        workspace=workspace.directory,
        steps=tuple(step.id for step in schema.steps),
        request=request,
        authority=arguments.authority,
        baseline=arguments.baseline,
        mode=mode,
        consent=consent,
        skill=PackagePaths.jev_skill(),
        pauses=schema.has_pauses,
        review_rows=review_questions.prompt_rows(
            None if size is None else str(size),
            workspace.schema_path.read_bytes(),
            catalogue=cli._pack_catalogue(workspace),
        ),
    )
    # Every refusal that can happen has happened: only now the workspace is written.
    if mode != recorded:
        WorkspaceMode(workspace).write(mode)
    if examine is not None:
        ExamineLevelBinding(workspace.examine_level_path).apply(examine)
    _print_proposal(cli, schema, workspace, raw)
    print(text + ("" if examine is None else examine.section()), end="")
    return 0


def _print_proposal(
    cli: object, schema: Mode, workspace: Workspace, request_text: str
) -> None:
    """Prints the slice proposal of an M or L request with no slices before the executor block; nothing is written."""
    for line in slice_command.proposal_lines(
        cli._declared_size(schema, workspace), request_text
    ):
        print(line)

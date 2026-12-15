"""The shell of `nwexpress init`: it reads the schema, the storage policy, the git baseline and the kit through its adapters,
asks the nwcore init plan which template files the workspace receives, and writes them. Every refusal comes before the
first write; the template bytes are copied only after the schema, the baseline and the kit are written.
"""

from __future__ import annotations

import shlex
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.configuration import ConfigurationLocations
from nwcore.configuration.tier_files import tier_location
from nwcore.configuration.tiers import REPOSITORY
from nwcore.engine.init_verb import init_plan
from nwcore.paths.blocker import SYMLINK
from nwcore.paths.first_blocker import first_blocker
from nwexpress.application.initializer import Initializer
from nwexpress.application.storage_guard import admit_directory, read_policy
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.retired_schema import is_retired_name, retired_refusal
from nwexpress.domain.template_file import (
    blocked_refusal,
    escape_refusal,
    relative_parts,
)
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.checkout_commit import CheckoutCommit
from nwexpress.infrastructure.current_schema_reader import shipped_current_schema
from nwexpress.infrastructure.skills_root import CHECKOUT_SKILLS
from nwexpress.infrastructure.state_strategy import declared_strategy
from nwexpress.infrastructure.workspace import Workspace


if TYPE_CHECKING:
    from nwcore.paths.blocker import Blocker
    from nwexpress.domain.baseline import Baseline
    from nwexpress.infrastructure.run_identity import RunIdentity


def run_init(  # noqa: PLR0913, PLR0917 - each argument is one declared input of the init call
    cli: object,
    schema_path: str | None,
    identity: RunIdentity,
    base: str,
    mode: str | None,
    skills: str | None,
) -> int:
    """One init call through the command line adapter `cli`, which supplies the schema lookup, the root admission and the hook guard."""
    initializer = Initializer(cli._how)
    # init creates the anchor: its root is the current directory, admitted by the delivery-root guard, not by the resolver
    # (ADR-CORE-003 D12); its lines name that root.
    cli._how.bind_run(identity.feature, Path.cwd)
    if schema_path is not None and is_retired_name(schema_path):
        current = shipped_current_schema().name
        command = cli._how.command("init", *cli._how.run_args())
        raise retired_refusal(
            schema_path,
            how=f"{command}  # creates the workspace from the shipped current schema {current}",
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        )
    if schema_path is not None:
        unshipped = cli._unshipped_refusal(
            schema_path, cli._how.command("init", *cli._how.run_args())
        )
        if unshipped is not None:
            raise unshipped
    lookup = cli._plugin_flow(schema_path)
    plugin_flow = lookup.flow
    schema_source = (
        plugin_flow.schema
        if plugin_flow is not None
        else cli._schema_source(schema_path)
    )
    if plugin_flow is None:
        cli._refactor_copy_refusal(schema_source, lookup.loaded)
    cli._admit_root(Path.cwd(), "init")
    policy = read_policy(Path.cwd(), Path.home())
    directory = identity.state_under(Path.cwd())
    workspace = Workspace(directory, directory, identity.decision_under(Path.cwd()))
    for warning in admit_directory(
        directory,
        policy=policy,
        command="init",
        configuration=tier_location(REPOSITORY, ConfigurationLocations.of(Path.cwd())),
        lane=False,
    ):
        print(warning, file=sys.stderr)
    prepared = initializer.prepare(
        schema_source,
        workspace,
        skills_source=Path(skills).resolve() if skills else CHECKOUT_SKILLS,
        commit=CheckoutCommit.read(),
        plugin=(
            None
            if plugin_flow is None
            else {"name": plugin_flow.plugin, "version": plugin_flow.version}
        ),
        pack_files=None if plugin_flow is None else plugin_flow.pack_files,
    )
    plan = init_plan(prepared.schema)
    init_how = cli._how.command(
        "init",
        "--schema",
        str(schema_source.resolve()),
        *cli._how.run_args(),
    )
    copies = _template_copies(plan.template_files, schema_source, workspace, init_how)
    cli._guard_hooks(Path.cwd())
    strategy = declared_strategy(Path.cwd(), Path.home())
    initializer.write(
        prepared,
        schema_source,
        workspace,
        Path.cwd(),
        base,
        mode=mode,
        strategy=strategy,
    )
    _write_templates(copies)
    print(f"initialized workspace {directory} with {len(plan.step_ids)} steps")
    _report_baseline(BaselineStore(workspace).read())
    return 0


@dataclass(frozen=True)
class _TemplateCopy:
    """One template file the workspace receives: its path under the workspace templates folder and its bytes."""

    target: Path
    content: bytes


def _template_copies(
    names: tuple[str, ...], schema_source: Path, workspace: Workspace, init_how: str
) -> tuple[_TemplateCopy, ...]:
    """Plans the copy of each declared template file before the workspace is published. The workflow folder and the workspace
    are each resolved once here, and every path is walked from its root with lstat: a name that leaves its folder is refused,
    and so is a symbolic link or a file in the wrong place on the path, all before any write. A template the workflow folder
    does not hold is not refused here: the prompt route names it when a step needs that template, so a workflow that declares
    a template it never uses still inits."""
    source_root = schema_source.parent.resolve()
    target_root = workspace.directory.resolve()
    copies: list[_TemplateCopy] = []
    for name in names:
        parts = relative_parts(name)
        if parts is None:
            raise escape_refusal(
                name, source_root, _escape_how(name, schema_source, init_how)
            )
        source = _within(
            source_root,
            parts,
            name,
            init_how,
            note="put the template file itself at that path; ",
        )
        if not source.is_file():
            continue
        target = _within(target_root, ("templates", *parts), name, init_how, note="")
        copies.append(_TemplateCopy(target, source.read_bytes()))
    return tuple(copies)


def _within(
    root: Path, parts: tuple[str, ...], name: str, init_how: str, *, note: str
) -> Path:
    """The path root/parts, when no component on it is a symbolic link or has the wrong kind and it stays inside root;
    otherwise the refusal, which names the component and the command that removes it."""
    blocker = first_blocker(root, parts)
    if blocker is not None:
        raise blocked_refusal(
            name,
            blocker.path,
            blocker.reason,
            _blocked_how(blocker, note, init_how),
        )
    path = root.joinpath(*parts)
    if not path.parent.resolve().is_relative_to(root):
        raise escape_refusal(
            name,
            root,
            f"remove the path element that leaves {root}; then re-run: {init_how}",
        )
    return path


def _blocked_how(blocker: Blocker, note: str, init_how: str) -> str:
    """The HOW of a blocked copy. The path is quoted for the shell and `rm --` ends option parsing, so the remedy printed
    before `then re-run:` runs as it is printed for any path; the note, if any, comes before the remedy."""
    path = shlex.quote(str(blocker.path))
    if blocker.reason == SYMLINK:
        return f"{note}remove the symlink: rm -- {path}; then re-run: {init_how}"
    return f"{note}move {path} aside; then re-run: {init_how}"


def _write_templates(copies: tuple[_TemplateCopy, ...]) -> None:
    """Writes the planned copies once the workspace is published; a nested template file gets its folder first."""
    for copy in copies:
        copy.target.parent.mkdir(parents=True, exist_ok=True)
        copy.target.write_bytes(copy.content)


def _escape_how(name: str, schema_source: Path, init_how: str) -> str:
    plain = Path(name).name
    return (
        f"copy the file to {schema_source.parent / plain}, set the file key of its "
        f"[[template]] entry in {schema_source} to {plain!r}, then re-run: {init_how}"
    )


def _report_baseline(baseline: Baseline) -> None:
    if baseline.is_available:
        print(
            f"baseline: pre-feature base {baseline.sha} recorded for {baseline.top}; its tree is read from git while a RED or probe run needs it"
        )
        return
    print(
        f"WARNING: no pre-feature baseline: {baseline.reason}; every probe case will be recorded as could-not-verify against it, not as differing",
        file=sys.stderr,
    )

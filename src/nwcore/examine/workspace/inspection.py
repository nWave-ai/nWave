"""Whether an observed workspace is a fresh projection of the committed public files, or is contaminated."""

import posixpath

from nwcore.examine.suites.project_setup import ProjectSetup
from nwcore.examine.workspace.contamination import workspace_contaminated
from nwcore.examine.workspace.examination_workspace import ExaminationWorkspace
from nwcore.examine.workspace.layout import PUBLIC_DIRECTORY, SCRATCH_DIRECTORY
from nwcore.examine.workspace.workspace_rules import WorkspaceRules
from nwcore.paths.containment import contained
from nwcore.result.checks import checked
from nwcore.result.outcome import Built


def inspect_workspace(
    projection, workspace, checkout_roots, entries, rules: WorkspaceRules
):
    expected_files = {
        f"{PUBLIC_DIRECTORY}/{name}": content for name, content in projection.files
    }
    expected_dirs = frozenset(
        (
            PUBLIC_DIRECTORY,
            SCRATCH_DIRECTORY,
            *(parent for name in expected_files for parent in _parents(name)),
        )
    )
    scratch = f"{SCRATCH_DIRECTORY}/"
    actual = {entry.path: entry for entry in entries}
    problems = tuple(
        sorted(
            (
                *(name for name in expected_files if name not in actual),
                *(name for name in expected_dirs if name not in actual),
                *(
                    entry.path
                    for entry in entries
                    if entry.kind == "link" and not entry.path.startswith(scratch)
                ),
                *(
                    entry.path
                    for entry in entries
                    if not entry.path.startswith(scratch)
                    and (
                        (
                            entry.path in expected_files
                            and (
                                entry.kind != "file"
                                or entry.content != expected_files[entry.path]
                                or entry.writable
                            )
                        )
                        or (entry.path in expected_dirs and entry.kind != "dir")
                        or entry.path not in expected_files.keys() | expected_dirs
                    )
                ),
                *(
                    ("workspace",)
                    if any(
                        contained(workspace, root, rules.flavour)
                        for root in checkout_roots
                    )
                    else ()
                ),
            )
        )
    )
    return (
        checked(None, (workspace_contaminated(problems, rules.wording),))
        if problems
        else Built(
            ExaminationWorkspace(
                workspace,
                tuple(name for name, _ in projection.files),
                rules.flavour,
                ProjectSetup(
                    tuple(command.name for command in projection.commands),
                    projection.suites,
                ),
            )
        )
    )


def _parents(name):
    parent = posixpath.dirname(name)
    return () if not parent else (parent, *_parents(parent))

"""The examine workspace as nwdes configures it: its file names and its wording.

The engine lives in nwcore. This module supplies the examine tool's own literals and binds each engine decision to
them. The host's path flavour is not read here: the shell resolves it once and passes it to each decision that depends on
the host, so the decisions are functions of their inputs.
"""

import json

from nwcore.domain.configuration.checks.public_paths import declared_path_problem
from nwcore.examine.workspace.contamination import (
    workspace_contaminated as core_workspace_contaminated,
)
from nwcore.examine.workspace.declare import declare as core_declare
from nwcore.examine.workspace.declared_commands import (
    declaration_unreadable as core_declaration_unreadable,
)
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.executable_refusals import (
    executable_defect as core_executable_defect,
)
from nwcore.examine.workspace.inspection import (
    inspect_workspace as core_inspect_workspace,
)
from nwcore.examine.workspace.launch_refusals import (
    executable_changed as core_executable_changed,
)
from nwcore.examine.workspace.launch_refusals import (
    executable_launch_failure as core_executable_launch_failure,
)
from nwcore.examine.workspace.probe_launch import prepare_probe as core_prepare_probe
from nwcore.examine.workspace.probe_request import ProbeRequest
from nwcore.examine.workspace.projection import (
    public_projection as core_public_projection,
)
from nwcore.examine.workspace.public_set_refusals import (
    uncommitted_public_declaration as core_uncommitted_public_declaration,
)
from nwcore.examine.workspace.read_access import prepare_read as core_prepare_read
from nwcore.examine.workspace.windows_probe import (
    launched_by_path_note as core_launched_by_path_note,
)
from nwcore.examine.workspace.windows_probe import (
    windows_probe_note as core_windows_probe_note,
)
from nwcore.examine.workspace.workspace_rules import WorkspaceRules
from nwdes import prose
from nwdes.configuration.keys import EXAMINE_PUBLIC
from nwdes.configuration.locations import LOCATIONS


CONFIGURATION_FILE = "/".join(LOCATIONS.segments("configuration.file"))
DECLARATION_FILE = "/".join(LOCATIONS.segments("configuration.examine"))
PYTHON_MANIFEST = "pyproject.toml"
MANIFESTS = (PYTHON_MANIFEST, DECLARATION_FILE)
WINDOWS_GUARANTEE = (
    "The examiner checks each name of a declared command's path for a reparse point and refuses one, requires the "
    "declared file to be a regular file ending in .exe, keeps that file held open for the run, and compares its identity "
    "with the path just before it starts the program by its path. The file is not pinned: the window between that "
    "comparison and the process creation is not closed. The following was observed on a real Windows runner "
    "(windows-latest): a real junction and a real symbolic link on the declared path were refused; a real .exe was "
    "admitted and started; a rename and a delete of the held file were refused by Windows (PermissionError, winerror 32) "
    "when the same process attempted them; an open for writing of the held file by that process was allowed. The "
    "examiner sets no share mode of its own. Not observed: other Windows versions, other file systems, antivirus "
    "software, long paths, a directory on the path being renamed, and another process opening or writing the held file."
)
WORDING = ExamineWording(
    python_manifest=PYTHON_MANIFEST,
    declaration_file=DECLARATION_FILE,
    actor="the examiner",
    prompt="the examine prompt",
    probe_prefix="nwdes examine probe:",
    windows_guarantee=WINDOWS_GUARANTEE,
    during_run="while the examination runs",
    copy_then_examine="then examine the copy.",
    no_declaration_title="InputUnreadable: no examination declaration at HEAD",
    no_declaration_why=(
        "examining a candidate needs its public commands and the built executable each one runs, "
        "and HEAD commits no declaration of them"
    ),
    no_descriptor_walk_how=(
        "Examine the candidate on a platform with descriptor-relative no-follow opens (Linux or macOS): "
        "run the examine prompt there, then probe and read there."
    ),
    probe_refusal="ProbeRefused",
    probe_admission="Only declared console scripts with workspace-relative arguments are admitted.",
    probe_refused_how=(
        "Use nwdes examine probe --workspace W -- COMMAND ARGS with an admitted "
        "command and arguments resolving inside W from scratch."
    ),
    read_refusal="ReadRefused",
    read_admission="Read accepts only paths under the public projection with no symlink component.",
    read_refused_how="Use nwdes examine read --workspace W with a path relative to W/public.",
    contaminated_how=(
        "Build a fresh examination workspace with nwdes prompt --role nw-user-examiner --task examine, "
        "using a system temporary directory outside both checkouts."
    ),
    longer_level_command="nwave-ai rigor --examine-level",
    configuration_file=CONFIGURATION_FILE,
    public_key=EXAMINE_PUBLIC,
    default_public_folders=prose.DEFAULT_ROOTS,
    public_declaration_example=json.dumps({"examine": {"public": ["README.md"]}}),
)


def _rules(flavour):
    return WorkspaceRules(WORDING, flavour)


def declare(manifests):
    return core_declare(manifests, WORDING, declared_path_problem)


def declaration_unreadable():
    return core_declaration_unreadable(WORDING)


def executable_defect(path, status, build):
    return core_executable_defect(path, status, build, WORDING)


def executable_launch_failure(path, error, build):
    return core_executable_launch_failure(path, error, build, WORDING)


def executable_changed(path, build):
    return core_executable_changed(path, build, WORDING)


def windows_probe_note(path):
    return core_windows_probe_note(path, WORDING)


def launched_by_path_note(path, error):
    return core_launched_by_path_note(path, error, WORDING)


def workspace_contaminated(entries):
    return core_workspace_contaminated(entries, WORDING)


def public_projection(entries, blobs, declared, candidate, executables):
    files = tuple((name, blobs[name]) for name, _ in entries)
    return core_public_projection(files, declared, candidate, executables, WORDING)


def uncommitted_public_declaration(committed, working):
    return core_uncommitted_public_declaration(committed, working, WORDING)


def inspect_workspace(projection, workspace, checkout_roots, entries, flavour):
    return core_inspect_workspace(
        projection, workspace, checkout_roots, entries, _rules(flavour)
    )


def prepare_probe(  # noqa: PLR0913, PLR0917 - the six declared inputs are the probe's own, the host flavour among them
    projection, workspace, argv, resolved_arguments, runtime, flavour
):
    return core_prepare_probe(
        projection,
        workspace,
        ProbeRequest(tuple(argv), tuple(resolved_arguments)),
        runtime,
        _rules(flavour),
    )


def prepare_read(workspace, path, resolved, symlink, flavour):
    return core_prepare_read(workspace, path, resolved, symlink, _rules(flavour))

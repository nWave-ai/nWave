"""Command-line adapter: parses arguments, calls the application and prints WHAT, WHY and HOW on refusal."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, cast

from nwcore.adapters.checkout_reads import CheckoutReads
from nwcore.adapters.cli.verb_shell import build_parser, run_call, write_refusal
from nwcore.adapters.lane.process_table import read_process_table
from nwcore.adapters.lane.rebuildable_rules import builtin_rules
from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwcore.domain.command_catalog.shared_flags import SHARED_FLAGS
from nwcore.domain.command_spec.argument_spec import ArgumentSpec
from nwcore.domain.command_spec.command_spec import CommandSpec
from nwcore.domain.command_spec.subcommand_group import SubcommandGroup
from nwcore.domain.configuration.common_keys import JEV
from nwcore.domain.flow.reported_refusal import ReportedRefusal
from nwcore.domain.flow.verb_call import VerbCall
from nwcore.domain.lane.folder_state import FolderState
from nwcore.domain.lane.hook_outcome import HookOutcome
from nwcore.review.derived_verdict import DerivedIncomplete, DerivedRejected
from nwexpress.application import (
    candidate_size,
    review_lines,
    review_questions,
    rework,
    slice_review,
)
from nwexpress.application.clone_lane import open_lane_feature
from nwexpress.application.commit_hooks import ensure_hooks
from nwexpress.application.declared_change_lines import request_lines
from nwexpress.application.delivery_root import (
    is_prefeature_root,
    require_delivery_root,
)
from nwexpress.application.feature_document import document_relative_path
from nwexpress.application.how_line import HowLine
from nwexpress.application.reclaim import reclaim_delivery
from nwexpress.application.stale_folders import list_stale_folders
from nwexpress.configuration.git_private import PRIVATE_GIT_PATH
from nwexpress.domain.current_schema import is_unshipped_name, unshipped_name_refusal
from nwexpress.domain.delivery_root import lane_checkout_refusal
from nwexpress.domain.kit import KitRecord
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.pack_pin import pin_refusal
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure import (
    declared_tiers,
    review_store,
    slice_state,
    verb_routes,
)
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.command_runner import CommandRunner
from nwexpress.infrastructure.current_schema_reader import (
    names_an_existing_file,
    shipped_current_schema,
)
from nwexpress.infrastructure.declared_tiers import size_rules_declared_at
from nwexpress.infrastructure.kit_store import KitStore
from nwexpress.infrastructure.pack_store import PackStore
from nwexpress.infrastructure.package_paths import PackagePaths
from nwexpress.infrastructure.plugins.load_standing import LoadStanding
from nwexpress.infrastructure.plugins.plugin_flow_lookup import PluginFlowLookup
from nwexpress.infrastructure.plugins.plugins_in_effect import (
    plugin_flow_named,
    plugin_standing,
)
from nwexpress.infrastructure.prose_carry import ProseCarry
from nwexpress.infrastructure.refusing_parser import RefusingParser
from nwexpress.infrastructure.review_store import ReviewStore
from nwexpress.infrastructure.run_identity import (
    RunIdentity,
    resolve_run,
    run_flags,
)
from nwexpress.infrastructure.run_journal import run_journal
from nwexpress.infrastructure.size_state import current_declaration, size_state
from nwexpress.infrastructure.skills_root import (
    CHECKOUT_SKILLS,
    default_skills_directory,
    installed_skills,
)
from nwexpress.infrastructure.workflow_file import read_workflow_bytes
from nwexpress.infrastructure.workspace_entry import WorkspaceEntry


if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable, Sequence

    from nwcore.adapters.head_read import HeadRead
    from nwcore.domain.flow.verb_route import Row
    from nwcore.domain.lane.lane_folder_entry import LaneFolderEntry
    from nwcore.domain.lane.process_table_read import ProcessTableRead
    from nwcore.lane.open.hook_report import HookReport
    from nwcore.mode import Mode, Size
    from nwexpress.application.admission import Admission
    from nwexpress.infrastructure.workspace import Workspace


BRIEF_KINDS = ("summary", "decisions", "trace")

# The --mode choices of the prompt command; nwcore.mode's RunMode owns what each one means and refuses the others.
PROMPT_MODES = ("auto", "interactive")

# The process table of `lane folders` is the /proc the operating system shows; it is a fixed port, not a setting.
PROCESS_TABLE = Path("/proc")
FOLDER_LABELS = {
    FolderState.STALE: "STALE",
    FolderState.STALE_UNPROVEN: "STALE-UNPROVEN",
    FolderState.IN_USE: "IN USE",
    FolderState.UNDECIDED: "UNDECIDED",
}


def _process_table() -> ProcessTableRead:
    """The working directories of the processes the operating system shows, read through the /proc adapter."""
    return read_process_table(PROCESS_TABLE)


def _listing_line(entry: LaneFolderEntry) -> str:
    """One line of the stale listing: the state, the folder by its full path, its size and its age; a state other than STALE
    also names its reason. Every line ends with the foreign processes the folder's permissions ruled out, as its own figure,
    so a count of zero for the unreadable processes never reads as no foreign process existing."""
    if entry.size_bytes is None or entry.age_days is None:
        measured = "size=unknown age=unknown"
    else:
        measured = f"size={entry.size_bytes} bytes age={entry.age_days} days"
    head = f"{FOLDER_LABELS[entry.state]} {entry.folder} {measured}"
    text = head if entry.state is FolderState.STALE else f"{head}: {entry.reason}"
    return (
        f"{text}; {entry.ruled_out} foreign processes with an unreadable working directory "
        "ruled out by the folder permissions (this does not prove that none holds the folder)"
    )


CLEARABLE_STATES = frozenset((FolderState.STALE, FolderState.STALE_UNPROVEN))
CLEARING_LINE = (
    "CLEARING: this listing deletes nothing. After the owner's go, the root removes each folder listed as STALE or "
    "STALE-UNPROVEN, by its full path, by name, one at a time.\n"
    "NOTE: the listing cannot rule out an unreadable process that entered a folder before its permissions were restricted; "
    "such a process may still hold the folder (owner decision, 8 Dec 2026)."
)


SHARED_INSTALL_OUTCOMES = (HookOutcome.INSTALLED, HookOutcome.INSTALLED_KEEPING_FOREIGN)
HOOK_STATUS: dict[HookOutcome, str] = {
    HookOutcome.ALREADY_INSTALLED: "hooks: {root} already has the commit-msg and pre-commit hooks",
    HookOutcome.INSTALLED: "hooks: installed the commit-msg and pre-commit hooks in {root}",
    HookOutcome.INSTALLED_KEEPING_FOREIGN: "hooks: installed the commit-msg and pre-commit hooks in {root}; a hook already there was moved to its .legacy name by pre-commit",
    HookOutcome.NOT_DECLARED: "WARNING: no commit hooks installed in {root}: it has no .pre-commit-config.yaml, so it declares no commit hooks and its commits are not checked by them",
    HookOutcome.GIT_UNAVAILABLE: "WARNING: no commit hooks checked in {root}: git cannot be run here, so no commit can be made from it in this environment",
    HookOutcome.OWN_HOOKS_PRESENT: "hooks: {root} already has its own commit hooks and no .pre-commit-config.yaml; they check its commits, and nwexpress installs none there",
    HookOutcome.IN_PLACE_HOOKS_PRESENT: "hooks: {root} already has its own commit hooks in {hooks_dir}; nothing was installed or moved",
}
HOOK_STATUS_DECLARED: dict[HookOutcome, frozenset[str]] = {
    HookOutcome.IN_PLACE_HOOKS_PRESENT: frozenset({"root", "hooks_dir"}),
}


def _finding_text_flags() -> tuple[ArgumentSpec, ...]:
    """The four text flags of a note and of a finding: what, why, how and the locator, each empty by default."""
    return tuple(
        ArgumentSpec((flag,), default="", help=meaning)
        for flag, meaning in (
            ("--what", "what is wrong"),
            ("--why", "why it matters"),
            ("--how", "how to fix it"),
            ("--locator", "PATH:LINE, or the id of the promise, scenario or ADR row"),
        )
    )


def command_tree(installed: Path, checkout: Path) -> SubcommandGroup:
    """The declared verb tree of nwexpress: each command, subcommand and argument with the help the tool shows, in the order
    the help lists them. The help texts are the tool's; nwcore's shell builds the parser from this value."""
    work_help = "declare the delivery's size, S, M or L: the steps it makes due; lowering needs the owner's note and id"
    answer_set = CommandSpec(
        name="set",
        help="record the answer to one printed question; every defect of the answer is refused in one pass",
        arguments=(
            *run_flags(
                "the repository the case runs in; its lane <lanes.root>/<feature> is the clone when it exists (default: cwd)"
            ),
            ArgumentSpec(
                ("--subject",),
                default="",
                help="the candidate identity the packet froze, as it prints it",
            ),
            ArgumentSpec(
                ("--question",),
                default="",
                help="the id of the question, as the packet prints it",
            ),
            ArgumentSpec(
                ("--answer",),
                default="",
                help="yes, no, or not-judged; any other word is named with the other defects of the answer and nothing is recorded. A no carries expected, observed and, for a case question, red",
            ),
            ArgumentSpec(
                ("--locator",),
                help="PATH:LINE, or the id of the promise, scenario or ADR row; a missing locator is reported with the other defects of the answer",
            ),
            ArgumentSpec(("--expected",), help="for a no: what the row requires"),
            ArgumentSpec(("--observed",), help="for a no: what the candidate shows"),
            ArgumentSpec(
                ("--red",),
                help="for a no to a case question: one command, run without a shell, that fails on the candidate",
            ),
            ArgumentSpec(
                ("--reason",), help="for a not-judged: the evidence that is absent"
            ),
            ArgumentSpec(
                ("--remediation",),
                help="how the defect is to be fixed, as the owner reads it",
            ),
            ArgumentSpec(
                ("--stage",),
                help="for a no: where it was found: review, gate or person. Any other word is named with the other defects of the answer and nothing is recorded",
            ),
            ArgumentSpec(
                ("--mechanical",),
                help="for a no: whether a mechanical check also saw the defect: seen, not-seen or not-checked. Any other word is named with the other defects of the answer",
            ),
            ArgumentSpec(
                ("--kind",),
                help="for a no: what the no is about, behaviour, process-with-effect or form-report; a no is refused without one, and another answer does not read it",
            ),
        ),
    )
    review_answer = CommandSpec(
        name="answer",
        help="record the answer to one question the packet printed for the frozen candidate; a yes, a no or a not-judged, each with its locator. Copy the row's line from the packet's 'How to answer' list and replace only the <...> placeholders: the options it shows are the ones the check requires for that row",
        subcommands=SubcommandGroup(
            dest="answer_command", metavar="SUBCOMMAND", commands=(answer_set,)
        ),
    )
    review_observation = CommandSpec(
        name="observation",
        help="record one observation of the review: the evidence a danger-floor finding cites by its id (R1, R2, ...)",
        subcommands=SubcommandGroup(
            dest="observation_command",
            metavar="SUBCOMMAND",
            commands=(
                CommandSpec(
                    name="add",
                    help="record one observation with its text",
                    arguments=(
                        *run_flags(
                            "the project the observation was made in (default: cwd)"
                        ),
                        ArgumentSpec(
                            ("--text",),
                            default="",
                            help="the observation, in the reviewer's words",
                        ),
                    ),
                ),
            ),
        ),
    )
    review_note = CommandSpec(
        name="note",
        help="record a defect outside the questions: a note that is kept for the record and never blocks a verdict",
        subcommands=SubcommandGroup(
            dest="note_command",
            metavar="SUBCOMMAND",
            commands=(
                CommandSpec(
                    name="add",
                    help="record one note",
                    arguments=(
                        *run_flags("the project the note is about (default: cwd)"),
                        ArgumentSpec(
                            ("--subject",),
                            default="",
                            help="the candidate identity the packet froze, as it prints it",
                        ),
                        *_finding_text_flags(),
                    ),
                ),
            ),
        ),
    )
    review_finding = CommandSpec(
        name="finding",
        help="record a danger-floor finding: a defect of loss, silent-wrong or security that blocks the verdict and cites a recorded observation",
        subcommands=SubcommandGroup(
            dest="finding_command",
            metavar="SUBCOMMAND",
            commands=(
                CommandSpec(
                    name="add",
                    help="record one danger-floor finding",
                    arguments=(
                        *run_flags("the project the finding is about (default: cwd)"),
                        ArgumentSpec(
                            ("--subject",),
                            default="",
                            help="the candidate identity the packet froze, as it prints it",
                        ),
                        ArgumentSpec(
                            ("--floor",),
                            default="",
                            help="the danger class: loss, silent-wrong or security; any other word is named with the other defects of the finding",
                        ),
                        ArgumentSpec(
                            ("--observation",),
                            default="",
                            help="the id of the recorded observation it cites, as it prints it (R1, R2, ...)",
                        ),
                        ArgumentSpec(
                            ("--owner",),
                            default="",
                            help="the owner that must fix it: oracle, design, implementation or product; any other word is named with the other defects",
                        ),
                        *_finding_text_flags(),
                    ),
                ),
            ),
        ),
    )
    review_close = CommandSpec(
        name="close",
        help="record a reviewer's verdict for the candidate the packet froze; a verdict for a changed candidate is refused",
        arguments=(
            *run_flags("the project whose candidate was judged (default: cwd)"),
            ArgumentSpec(
                ("--reviewer",), default="", help="who gives the verdict, as an id"
            ),
            ArgumentSpec(
                ("--candidate",),
                default="",
                help="the candidate identity the reviewer judged, as the packet prints it",
            ),
        ),
    )
    lane_open = CommandSpec(
        name="open",
        help="open a delivery worktree: a git linked worktree on a new branch lane/<feature> at the base commit, at <lanes.root>/<feature> of the repository, with the commit-msg and pre-commit hooks active and the trunk guard installed; refuses a RAM-backed or nearly full target",
        description=(
            "Opens the delivery as a git linked worktree, not a full clone: the worktree shares the repository's objects, "
            "its hook directory and its config. Its branch is lane/<feature>, and its folder is <lanes.root>/<feature> "
            "under the repository, where lanes.root defaults to lanes. The trunk guard refuses "
            "updates of lanes.trunk from a worktree: it stops ACCIDENTS only; a process that sets core.hooksPath or skips "
            "hooks is not stopped, and the recovery is the reflog of the trunk and the single-writer rule. Storage keys "
            "(storage.min_free_gib, storage.forbidden_filesystems, storage.forbidden_sources) live in the repository or "
            "global .nwave/config.json. For a swarm, open one lane per delivery, each from its own --base, give each "
            "lane one executor, and let the root alone write the trunk; the base may be the tip of another lane's "
            "branch when a slice depends on that slice's code."
        ),
        arguments=(
            ArgumentSpec(
                ("--repo-root",),
                required=True,
                help="the path of a git checkout on this machine; the worktree is added to its repository",
            ),
            ArgumentSpec(
                ("--feature",),
                required=True,
                help="the feature the lane is for: one folder name, which names the folder and the branch lane/<feature>",
            ),
            ArgumentSpec(
                ("--base",),
                required=True,
                help="the revision the delivery starts at, declared by you and never guessed; for example HEAD",
            ),
            ArgumentSpec(
                ("--min-free-gib",),
                value_type=int,
                metavar="GIB",
                help="the free space the lane folder volume keeps, in whole GiB; overrides storage.min_free_gib from every configuration tier for this command only",
            ),
            ArgumentSpec(
                ("--authorized-by",),
                metavar="TEXT",
                help="the human's words that authorize one more lane while lanes.open_limit lanes are already open; blank words are refused",
            ),
        ),
    )
    lane_reclaim = CommandSpec(
        name="reclaim",
        help="remove one finished delivery: its worktree, its branch and its workspace folder, only when nothing in it would be lost",
        description=(
            "Removes one delivery. Refuses, naming every blocker with what, why and how, when the worktree holds uncommitted "
            "or untracked files, when a commit of its branch is not integrated into the trunk by patch equivalence "
            "(git cherry; a cherry-picked commit counts as integrated), when a merge commit is not held by the trunk, or when "
            "an ignored path is not a rebuildable path (the closed list of folder names and root path prefixes the tool ships). A clean, "
            "integrated delivery is removed completely; the repository's object store is not touched. The trunk is an argument: "
            "reclaim never assumes it."
        ),
        arguments=(
            *run_flags(
                "the repository the delivery belongs to; its lane <lanes.root>/<feature> is removed (default: cwd)"
            ),
            ArgumentSpec(
                ("--trunk",),
                required=True,
                help="the trunk branch that the delivery must be integrated into, for example master",
            ),
        ),
    )
    lane_folders = CommandSpec(
        name="folders",
        help="list the lane temporary folders that belong to no live lane, with state and size; read-only, the tool never deletes",
        description=(
            "Lists the lane temporary folders of the project of the repository that belong to no live lane, one line each, "
            "read-only. STALE: no worktree of its name is registered in git, no readable process has it as working directory, "
            "and no unreadable working directory could hold it. STALE-UNPROVEN: the same, but some unreadable working directories "
            "could hold it; the line prints their count. IN USE: a readable process has it as working directory. UNDECIDED, with "
            "the reason: its worktrees are not known from this checkout. A folder of a live lane is not listed. This command never "
            "deletes a folder: the root removes each listed folder by its full path, one at a time, after the owner's go. A folder "
            "whose size or age cannot be read in full (a directory that cannot be listed, a file that cannot be measured, or a file "
            "that vanishes while it is read) is UNDECIDED, with the reason, and gives no size or age: a partial total is never "
            "printed. A lane folders root or project folder that cannot be listed stops the listing with a refusal. "
            "Working directories are read from /proc. A process of another user whose working directory cannot be read is ruled "
            "out of holding a folder when the folder's path denies it to that user (no execute for group or others, and not the "
            "owner); each folder line prints how many were ruled out, apart from the count that could hold it. Limit: a process of "
            "uid 0 can pass any mode, so root's unreadable working directories are always counted. Owner decision of 8 Dec 2026: a "
            "folder can be STALE while an unreadable process that entered it before its permissions were restricted still holds it, "
            "because the mode bits cannot show such a process; the listing prints the ruled-out count so the owner sees it. The count "
            "printed says how many could not be checked."
        ),
        arguments=(
            ArgumentSpec(
                ("--repo-root",),
                required=True,
                help="the main checkout of the repository whose lane temporary folders are listed",
            ),
        ),
    )
    return SubcommandGroup(
        dest="command",
        metavar="COMMAND",
        commands=(
            CommandSpec(
                name="init",
                help="create a workspace from a schema and its pre-feature baseline; run it in a delivery worktree made by nwexpress lane open or in a git linked worktree",
                arguments=(
                    ArgumentSpec(
                        ("--schema",),
                        help="the name of a shipped schema or the path of a schema file; without it the shipped current schema is used",
                    ),
                    *run_flags(
                        "the repository the run belongs to; its lane <lanes.root>/<feature> is the clone when it exists (default: cwd)"
                    ),
                    ArgumentSpec(
                        ("--mode",),
                        choices=PROMPT_MODES,
                        help="record the run mode at init; a later prompt with the other mode is refused (default: the first prompt records it)",
                    ),
                    ArgumentSpec(
                        ("--base",),
                        default="HEAD",
                        metavar="REV",
                        help="the pre-feature commit: its tree is exported into the workspace as a git repository holding one commit of it (default HEAD)",
                    ),
                    ArgumentSpec(
                        ("--skills",),
                        metavar="DIR",
                        help=f"copy the skills the run reads from DIR into the workspace kit (default: the skills of the checkout that holds this tool, {CHECKOUT_SKILLS})",
                    ),
                ),
            ),
            CommandSpec(
                name="record",
                help="record one step: nwexpress record STEP --FIELD VALUE",
            ),
            CommandSpec(
                name="sentences",
                help="print the numbered sentences of a request: --request FILE, or --feature and --repo-root for the REQUEST.md of that run",
                arguments=(
                    ArgumentSpec(
                        ("--request", "--file"),
                        help="the request file to number; --request is the preferred name, as prompt and next use it, and --file is the same option, kept for earlier callers",
                    ),
                    *run_flags(
                        "the repository of the run whose REQUEST.md is numbered when no --request is given (default: cwd)"
                    ),
                ),
            ),
            CommandSpec(
                name="request",
                help="write REQUEST.md in the workspace from the standing-block template and the sections given; refuses when a part is missing",
                raw_description=True,
                description=(
                    "Writes REQUEST.md in the workspace. The standing rules come from the one template file of the checkout;\n"
                    "the sections come from the options. The first line is the card line the board reads.\n"
                    "It checks that every card id is in board form, that the card, title, problem and acceptance are given, and that the\n"
                    "scratch folder, which defaults to <workspace>/.scratch when --scratch is omitted, is recorded as declared. Each section file is readable text, stdin is read by one section at most, and an\n"
                    "existing REQUEST.md is replaced only with --force.\n"
                    "The verb cannot judge the quality of the sections; it checks that they are present and readable."
                ),
                arguments=(
                    *run_flags(
                        "the repository the run belongs to; its run record is <checkout>/.git/nwdes/nwexpress/<feature> (default: cwd)"
                    ),
                    ArgumentSpec(
                        ("--card",),
                        help="the card id or ids of the delivery, for example t-0556 or t-0554, t-0555; the first line of the request",
                    ),
                    ArgumentSpec(
                        ("--title",), help="the title of the request, one line"
                    ),
                    ArgumentSpec(
                        ("--problem",),
                        help="file with the problem; - reads it from stdin",
                    ),
                    ArgumentSpec(
                        ("--deliver",),
                        help="file with what to deliver, optional; - reads it from stdin",
                    ),
                    ArgumentSpec(
                        ("--decisions",),
                        help="file with the owner's decisions, optional; - reads it from stdin",
                    ),
                    ArgumentSpec(
                        ("--acceptance",),
                        help="file with the acceptance; - reads it from stdin",
                    ),
                    ArgumentSpec(
                        ("--test-changes",),
                        help="file with the test changes the work expects, optional, one per line as GLOB | KIND | REASON; - reads it from stdin; a request without it declares none",
                    ),
                    ArgumentSpec(
                        ("--scratch",),
                        help="the scratch folder the request declares for the owner's record, for example /tmp/lane-7/scratch; omitted, it is <workspace>/.scratch",
                    ),
                    ArgumentSpec(
                        ("--force",),
                        action="store_true",
                        help="replace a REQUEST.md that already exists in the workspace",
                    ),
                ),
            ),
            CommandSpec(
                name="lane",
                help="open or reclaim one delivery lane: open makes a git linked worktree, reclaim removes a finished one",
                subcommands=SubcommandGroup(
                    dest="lane_command",
                    metavar="SUBCOMMAND",
                    commands=(lane_open, lane_reclaim, lane_folders),
                ),
            ),
            CommandSpec(
                name="kit",
                help="compare the installed skill copies with the checkout",
                subcommands=SubcommandGroup(
                    dest="kit_command",
                    metavar="SUBCOMMAND",
                    commands=(
                        CommandSpec(
                            name="status",
                            help="compare the installed skill copies with the checkout",
                            raw_description=True,
                            description=(
                                f"Compares the installed skill copies in\n  {installed}\n"
                                f"with the skills of the checkout in\n  {checkout}\n"
                                "Prints each file that differs, is missing from the installed copies or\n"
                                "exists only in them, then a verdict.\n"
                                "Exit 0 when the two folders are identical, exit 1 when they differ,\n"
                                "exit 2 when either folder cannot be read."
                            ),
                        ),
                    ),
                ),
            ),
            CommandSpec(
                name="prompt",
                help="print the express mode prompt for a workspace, a clone and a request",
                raw_description=True,
                description=(
                    "Prints the executor prompt for the workspace, the clone and the request.\n"
                    "The printed text is given to the executor UNCHANGED, as one block.\n"
                    "Giving the executor the path of the file that holds the printed text is allowed,\n"
                    "because the bytes stay identical. Any other change is not allowed: no summary,\n"
                    "no shortened line, no replaced block and no added note, because the executor's\n"
                    "work and its quality can be relied on only for the exact text the template renders."
                ),
                arguments=(
                    *run_flags(
                        "the repository the executor works in; its lane <lanes.root>/<feature> is the clone when it exists (default: cwd)"
                    ),
                    ArgumentSpec(
                        ("--mode",),
                        choices=PROMPT_MODES,
                        help="auto prints the plain delivery prompt; interactive adds the interactive protocol that stops for the owner",
                    ),
                    ArgumentSpec(
                        ("--request",),
                        required=True,
                        help="the request file, read verbatim",
                    ),
                    ArgumentSpec(
                        ("--authority",),
                        help="authority the executor reads first, as text",
                    ),
                    ArgumentSpec(
                        ("--baseline",), help="known baseline failures, as text"
                    ),
                    ArgumentSpec(
                        ("--template",),
                        help="shipped template name (a file in templates/ without .tmpl); the default is the manifest's default template",
                    ),
                    ArgumentSpec(("--jev",), help=SHARED_FLAGS[JEV]["meaning"]),
                ),
            ),
            CommandSpec(
                name="next",
                help="print the next step to record",
                arguments=(
                    *run_flags("the repository the run belongs to (default: cwd)"),
                    ArgumentSpec(
                        ("--request",),
                        help="the request file; its numbered sentences are shown with a step that maps them",
                    ),
                ),
            ),
            CommandSpec(
                name="work",
                help=work_help,
                subcommands=SubcommandGroup(
                    dest="work_command",
                    metavar="SUBCOMMAND",
                    commands=(
                        CommandSpec(
                            name="set",
                            help=work_help,
                            arguments=(
                                *run_flags(
                                    "the repository the run belongs to (default: cwd)"
                                ),
                                ArgumentSpec(
                                    ("--size",), required=True, help="S, M or L"
                                ),
                                ArgumentSpec(
                                    ("--why",),
                                    required=True,
                                    help="one sentence: why this size",
                                ),
                                ArgumentSpec(
                                    ("--request",),
                                    help="the request file with its '## Slices' or 'Slices:' section, one numbered line per slice; a size S request has one slice",
                                ),
                                ArgumentSpec(
                                    ("--owner-note",),
                                    help="the owner's note; required to lower the size",
                                ),
                                ArgumentSpec(
                                    ("--author",),
                                    help="the owner's id; required to lower the size",
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            CommandSpec(
                name="slice",
                help="declare the slices of a delivery from its request with plan; a delivery of one slice declares none",
                description=(
                    "A request lists its slices under '## Slices', one numbered line each. A slice is a thin vertical "
                    "slice (elephant carpaccio): an independently observable increment of value that a person can "
                    "demonstrate and judge on its own, never a layer such as the storage or the interface alone. "
                    "'plan' records the slices; 'next' starts the next one once the slice in force has an accepted verdict "
                    "for the candidate checked out now. The production-line figure that the review packet prints is a "
                    "signal of thickness, not a limit. To run several deliveries at once, see 'lane open' and the swarm "
                    "guidance of the skill nw-swarm."
                ),
                subcommands=SubcommandGroup(
                    dest="slice_command",
                    metavar="SUBCOMMAND",
                    commands=(
                        CommandSpec(
                            name="plan",
                            help="record the slices the request lists under '## Slices' or 'Slices:'; a request with one slice records nothing",
                            arguments=(
                                *run_flags(
                                    "the repository the run belongs to (default: cwd)"
                                ),
                                ArgumentSpec(
                                    ("--request",),
                                    help="the request file with its '## Slices' section, one numbered line per slice",
                                ),
                            ),
                        ),
                        CommandSpec(
                            name="next",
                            help="start the next slice once the slice in force has an accepted verdict for the candidate checked out now",
                            arguments=(
                                *run_flags(
                                    "the repository the run belongs to (default: cwd)"
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            CommandSpec(
                name="answer",
                help="answer the question that interactive mode asks after a pause step",
                arguments=(
                    *run_flags("the repository the run belongs to (default: cwd)"),
                    ArgumentSpec(
                        ("--author",),
                        required=True,
                        help="the id of the person who answers",
                    ),
                    ArgumentSpec(
                        ("--text",),
                        required=True,
                        help="the answer, in the person's words",
                    ),
                ),
            ),
            CommandSpec(
                name="replay",
                help="record again every stale step, in schema order, from the submission its latest record kept",
                arguments=(
                    *run_flags(
                        "the repository the steps run in; its lane <lanes.root>/<feature> is the clone when it exists (default: cwd)"
                    ),
                ),
            ),
            CommandSpec(
                name="review",
                help="record a reviewer's verdict for the candidate the packet froze; a verdict for a changed candidate is refused",
                subcommands=SubcommandGroup(
                    dest="review_command",
                    metavar="SUBCOMMAND",
                    commands=(
                        review_answer,
                        review_observation,
                        review_note,
                        review_finding,
                        review_close,
                    ),
                ),
            ),
            CommandSpec(
                name="packet",
                help="print the reviewer's packet and freeze the identity of the candidate it names; below the rows it prints, for each row, the filled 'review answer set' command of a yes and of a no, and one not-judged line",
                arguments=(
                    *run_flags("the project whose candidate is frozen (default: cwd)"),
                    ArgumentSpec(
                        ("--kind",),
                        default="",
                        choices=("review",),
                        help=SHARED_FLAGS["kind"]["meaning"],
                    ),
                    ArgumentSpec(
                        ("--class-decision",),
                        help=SHARED_FLAGS["class_decision"]["meaning"],
                    ),
                    ArgumentSpec(
                        ("--out",),
                        metavar="FILE",
                        help="write the packet into FILE, a NEW file inside the run's record folder (the workspace, which git keeps outside the candidate); an existing file is never replaced, and a refusal names a free name; the output is then the path and the candidate the packet froze",
                    ),
                ),
            ),
            CommandSpec(
                name="status",
                help="print every step with its revisions",
                arguments=run_flags("the repository the run belongs to (default: cwd)"),
            ),
            CommandSpec(
                name="export",
                help="print the journal as a JSON array",
                arguments=run_flags("the repository the run belongs to (default: cwd)"),
            ),
            CommandSpec(
                name="document",
                help="render Markdown from the journal, write it into the feature folder of the lane and print it; the default is the summary",
                arguments=(
                    *run_flags("the repository the run belongs to (default: cwd)"),
                    ArgumentSpec(
                        ("--kind",),
                        choices=BRIEF_KINDS,
                        help="print this document instead of the summary",
                    ),
                ),
            ),
        ),
    )


GUARDED_VERBS = frozenset({"packet", "review", "record", "document"})


class Cli:
    _command_head: HeadRead | None = None

    def __init__(self) -> None:
        self._how = HowLine()
        self._review_log = ReviewStore()
        self._prose_carry = ProseCarry()
        # The composition root supplies the slice store's reader to the record and replay commands, which read no infrastructure.
        self._slice_plan_of = slice_state.read
        self._identity: RunIdentity | None = None
        # The composition root decides the home folder and the skills defaults once, and passes them where they are used:
        # no module reads them at import (ADR-CORE-003 D1.5, A4 F6).
        self._home = Path.home()
        self._installed = installed_skills(self._home)
        self._checkout = CHECKOUT_SKILLS
        self._skills_default = default_skills_directory(self._installed, self._checkout)

    def _skills_in_effect(self) -> Path:
        """The skills folder a run names: skills.directory of the global configuration when a file sets it, else the default."""
        declared = declared_tiers.skills_directory_declared(self._home)
        return self._skills_default if declared is None else Path(declared)

    _call: tuple[str, ...] = ()

    def run(self, argv: list[str]) -> int:
        """One call of the tool: the verb runner runs it through this class's port methods, and the shell prints its refusal."""
        self._call = tuple(argv)
        return run_call(argv, self)

    def _parser(self) -> argparse.ArgumentParser:
        return build_parser(
            RefusingParser,
            "nwexpress",
            (
                "Record one step of a delivery at a time. Slices: a request lists thin vertical slices under "
                "'## Slices' (see 'slice'). Swarm: several deliveries advance at once, one executor and one lane per "
                "delivery ('lane open --base'), and the root alone writes the trunk; compose the trunk into a lane "
                "before any evidence is made. The skills nw-express, nw-swarm and nw-throughput and the guide "
                "docs/guides/nwexpress/README.md explain both."
            ),
            command_tree(self._installed, self._checkout),
        )

    def special_route(self, argv: Sequence[str]) -> Callable[[], int] | None:
        return verb_routes.special_route(self, list(argv))

    def parse(self, argv: Sequence[str]) -> VerbCall:
        arguments = self._parser().parse_args(list(argv))
        return VerbCall(arguments.command, arguments)

    def rows(self, stage: str, context: object) -> Sequence[Row]:
        """The route rows of one stage: the early stage needs no context, the setup stage the run identity, the workspace
        stage the workspace state the call entered."""
        if stage == "early":
            return verb_routes.early_rows(self)
        if stage == "setup":
            return verb_routes.setup_rows(self, context)
        return verb_routes.workspace_rows(self, context)

    def bind_run(self, arguments: object) -> RunIdentity:
        return self._bind_run(arguments.feature, arguments.repo_root)

    def enter_workspace(self, identity: object, arguments: object) -> WorkspaceEntry:
        """The workspace of the run once it is checked as initialized: its workflow and its journal, read here, and the clone
        root that the call's arguments carry from now on. The clone root is resolved before any workspace is read: a run that
        no lane, anchor or integrated feature names is refused first."""
        if getattr(arguments, "command", None) in GUARDED_VERBS:
            self._command_head = cast("RunIdentity", identity).pin_guarded()
        _ = identity.root
        workspace = self._initialized(identity)
        rules = size_rules_declared_at(identity.locations)
        schema, workflow = read_workflow_bytes(workspace.schema_path, rules)
        journal = run_journal(workspace).snapshot()
        arguments.root = str(identity.root)
        return WorkspaceEntry(workspace, workflow, journal, identity, schema)

    def fallback_text(self, state: object) -> str:
        return json.dumps(state.journal.to_list(), indent=2, sort_keys=True)

    def _bind_run(self, feature: str | None, repo_root: str | None) -> RunIdentity:
        """Resolves the run named by --feature and --repo-root and binds the command line to it; no configuration is read here."""
        identity = resolve_run(
            feature,
            repo_root,
            self._home,
            render=self._how.remedy_command,
            render_in=self._how.remedy_in,
            refused_call=self._repeated_call,
            is_prefeature=is_prefeature_root,
            relative_document=document_relative_path,
        )
        self._how.bind_run(identity.feature, lambda: identity.root)
        self._identity = identity
        return identity

    def _help_workspace(self, feature: str, repo_root: str | None) -> Workspace | None:
        """The workspace record help reads. Help never refuses: a run that cannot be located has no workspace to show."""
        try:
            return self._bind_run(feature, repo_root).open_workspace()
        except Refusal:
            return None

    def _initialized(self, identity: RunIdentity) -> Workspace:
        workspace = identity.open_workspace()
        if not workspace.is_initialized():
            raise Refusal(
                refusal_id=RefusalId.DANGLING_REFERENCE,
                what=f"workspace {workspace.state_directory} is not initialized",
                why="init copies the schema in and opens the journal; nothing can be recorded before that",
                how=self._how.command(
                    "init", "--schema", "<schema.toml>", *self._how.run_args()
                ),
            )
        state = KitStore(workspace).state()
        if isinstance(state, KitRecord) and state.plugin is not None:
            if PackStore.PART not in state.parts:
                raise Refusal(
                    refusal_id=RefusalId.CONFIGURATION_MALFORMED,
                    what=f"the kit record of {workspace.state_directory} names the plugin {state.plugin['name']!r} but holds no pack part",
                    why="a plugin run prints and runs from its pack copy, and the pack part is the pin of that copy; without it the copy is not pinned",
                    how=self._how.command(
                        "init", "--schema", "<schema.toml>", *self._how.run_args()
                    ),
                )
        if isinstance(state, KitRecord) and PackStore.PART in state.parts:
            refusal = pin_refusal(
                state.parts[PackStore.PART], PackStore(workspace).digest()
            )
            if refusal is not None:
                raise refusal
        return workspace

    @staticmethod
    def _unshipped_refusal(value: str, init_how: str) -> Refusal | None:
        """The refusal of a --schema value that names no shipped schema and no file, or None when the value is shipped, a path or a file."""
        shipped = frozenset(PackagePaths.shipped_schemas())
        if not is_unshipped_name(value, shipped, names_an_existing_file(value)):
            return None
        return unshipped_name_refusal(
            value, shipped, shipped_current_schema().name, init_how
        )

    def _plugin_flow(self, value: str | None) -> PluginFlowLookup:
        """The locked plugin's flow that a --schema name starts (flow None: a path or a base schema name never belongs to a plugin),
        with the plugin names the lookup loaded, or None when it read no lock."""
        if value is None or "/" in value or "\\" in value:
            return PluginFlowLookup(flow=None, loaded=None)
        return plugin_flow_named(Path.cwd(), value.removesuffix(".toml"), self._home)

    def _pack_catalogue(self, workspace):
        """The question catalogue of the run's pack copy, or None for a base run: a plugin run prints the rows of its own copy."""
        return review_questions.copy_catalogue(PackStore(workspace).files())

    def _refactor_copy_refusal(
        self, schema: Path, loaded: tuple[str, ...] | None
    ) -> None:
        """An old refactoring copy (first line refactor-v1) runs under the refactoring plugin's rules: refused while that plugin
        is out of effect. The rule reads the first line only: the schema bytes of the old copy and of the plugin flow hold the same
        keys, so no byte-level pack key exists to test here (the pack part and plugin field of the kit record exist only after
        init). A path that is not a readable file is left to the schema reader, which refuses it with what, why and how."""
        try:
            content = schema.read_bytes()
        except OSError:
            return
        if LengthFloors.declared_version(content) != "refactor-v1":
            return
        standing = plugin_standing(Path.cwd(), "refactor-flow", self._home, loaded)
        if standing is LoadStanding.IN_EFFECT:
            return
        if standing is LoadStanding.NOT_LOADED:
            raise Refusal(
                refusal_id=RefusalId.MISSING_FACT,
                what=f"the schema {schema} is the refactoring copy refactor-v1, which belongs to the plugin refactor-flow, and this project's lock does not name that plugin",
                why="an old refactoring copy has its review rows and floors from the plugin; with no plugin in the lock the copy has no rules to run under",
                how="nwave-ai plugin add nWave-ai/nwave-refactor-flow COMMIT, with the full 40-character commit you reviewed",
            )
        raise Refusal(
            refusal_id=RefusalId.MISSING_FACT,
            what=f"the schema {schema} is the refactoring copy refactor-v1, which belongs to the plugin refactor-flow, and that plugin is out of effect in this project",
            why="an old refactoring copy has its review rows and floors from the plugin; with the plugin out of effect the copy has no rules to run under",
            how="nwave-ai plugin enable refactor-flow",
        )

    @staticmethod
    def _schema_source(value: str | None) -> Path:
        """No value is the shipped current schema; a shipped schema named without a folder (its file name, with or without the extension) is that file; any other value is a path."""
        if value is None:
            return shipped_current_schema()
        if "/" not in value and "\\" not in value:
            name = value if value.endswith(".toml") else f"{value}.toml"
            if (PackagePaths.SCHEMAS / name).is_file():
                return PackagePaths.SCHEMAS / name
        return Path(value).resolve()

    def _lane(self, arguments) -> int:
        if arguments.lane_command == "open":
            return self._lane_open(
                arguments.repo_root,
                arguments.feature,
                arguments.base,
                arguments.min_free_gib,
                arguments.authorized_by,
            )
        if arguments.lane_command == "folders":
            return self._lane_folders(arguments.repo_root)
        identity = self._bind_run(arguments.feature, arguments.repo_root)
        return self._reclaim(
            str(identity.state), identity.state, identity.decision, arguments.trunk
        )

    def _lane_folders(self, repo_root: str) -> int:
        """Prints the stale listing, read-only, and says how the owner clears the folders it names. The clock and the /proc
        process table are read here, at the edge."""
        try:
            repo = resolve_location(Path(repo_root))
        except OSError as error:
            raise Refusal(
                refusal_id=RefusalId.INPUT_UNREADABLE,
                what=f"{repo_root} cannot be resolved: {error.strerror or error}",
                why="the listing decides on the worktrees and folders of the checkout it names, and cannot name them from a location it cannot resolve",
                how="give --repo-root the path of a git checkout, the main checkout of the repository, for example nwexpress lane folders --repo-root <checkout>",
            ) from None
        cache = declared_tiers.cache_folder_declared(repo, Path.home())
        entries = list_stale_folders(repo, cache, _process_table, time.time())
        for entry in entries:
            print(_listing_line(entry))
        if any(entry.state in CLEARABLE_STATES for entry in entries):
            print(CLEARING_LINE)
        return 0

    def _lane_open(
        self,
        repo_root: str,
        feature: str,
        base: str,
        min_free_gib: int | None,
        authorized_by: str | None,
    ) -> int:
        made = open_lane_feature(repo_root, feature, base, min_free_gib, authorized_by)
        for warning in made.warnings:
            print(warning, file=sys.stderr)
        print(
            f"created delivery worktree {made.dest} on branch {made.branch} at {made.commit}"
        )
        if made.authorized_by is not None:
            print("authorized by the human's words: " + made.authorized_by)
        print(
            f"lane temporary folder {made.folder} is the TMPDIR of this lane's test runs"
        )
        self._report_hooks(made.dest, made.hooks)
        return 0

    def _reclaim(self, workspace: str, state: Path, decision: Path, trunk: str) -> int:
        outcome = reclaim_delivery(
            Path(workspace).resolve(),
            state,
            decision,
            trunk,
            builtin_rules(),
            Path.home(),
        )
        for line in outcome.notes:
            print(line, file=sys.stderr)
        for refusal in outcome.refusals:
            write_refusal(Cli._reported(refusal))
        if outcome.refusals:
            return 2
        for removed in outcome.removed:
            print(f"removed {removed}")
        return 0

    def _reads(self) -> CheckoutReads:
        """The fact reads of the command: the run's own once a run is bound, else a new set (t-1142, round 5)."""
        return (
            CheckoutReads(PRIVATE_GIT_PATH)
            if self._identity is None
            else self._identity.reads
        )

    def _head(self, root: Path) -> HeadRead | None:
        """The HEAD answers of the named checkout, handed on as a value when root is that checkout; None otherwise, so the
        reader reads root itself. A guarded verb takes the value read at the start of its dispatch; any other verb takes the
        base's own answer through the identity (t-1158)."""
        identity = self._identity
        if identity is None or root.resolve() != identity.repo:
            return None
        if identity.guarded:
            return self._command_head
        return identity.repo_head

    def _admit_root(
        self, root: Path, command: str, workspace: Workspace | None = None
    ) -> Admission:
        """Refuses a root the delivery may not write in, before any write, hook installation or record; returns the top level
        it read and the HEAD answers of that top, which the command's later readers take as a value (t-1142, t-1158)."""
        baseline = None if workspace is None else BaselineStore(workspace).read()
        anchor = None if baseline is None else baseline.top
        base = None if baseline is None else baseline.sha
        return require_delivery_root(
            root,
            anchor=anchor,
            command=command,
            base=base,
            reads=self._reads(),
            head=self._head(root),
        )

    def admit_lane(self, identity: RunIdentity, command: str) -> None:
        """A guarded verb writes the run record in its lane's private folder: from any checkout other than the lane it
        refuses, before any write, and the line it prints runs from the lane (Amendment 3, C1 and C2)."""
        facts = identity.lane_facts()
        if facts is None:
            return
        refusal = lane_checkout_refusal(
            facts,
            command=command,
            how=self._how.command(*self._repeated_call(identity.lane)),
        )
        if refusal is not None:
            raise refusal

    def _repeated_call(self, lane: Path) -> list[str]:
        """The refused call's own arguments with every --repo-root removed (both forms) and one --repo-root <lane> appended.
        argparse keeps the last occurrence, so a repeated option must not survive, or the printed line is refused again."""
        tokens: list[str] = []
        skip_value = False
        for token in self._call:
            if skip_value:
                skip_value = False
            elif token == "--repo-root":
                skip_value = True
            elif not token.startswith("--repo-root="):
                tokens.append(token)
        return [*tokens, "--repo-root", str(lane)]

    def _guard_hooks(self, root: Path) -> None:
        self._report_hooks(root, ensure_hooks(root))

    @staticmethod
    def _report_hooks(root: Path, report: HookReport) -> None:
        from nwcore.binding import Syntax
        from nwexpress.application.bound_text import bound_text

        text = HOOK_STATUS.get(report.outcome)
        if text is None:
            return
        declared = HOOK_STATUS_DECLARED.get(report.outcome, frozenset({"root"}))
        line = bound_text(
            report.outcome.name,
            text,
            Syntax.SINGLE_BRACE,
            declared,
            {"root": str(root), "hooks_dir": str(report.hooks_dir)},
        )
        if report.shared and report.outcome in SHARED_INSTALL_OUTCOMES:
            line += (
                f"; the hook directory {report.hooks_dir} is shared with the other worktrees of this repository, "
                f"and these files in it changed: {', '.join(report.changed)}"
            )
        print(line, file=sys.stderr)

    def _review(self, arguments, workspace: Workspace, workflow: Mode) -> int:
        root = Path(arguments.root).resolve() if arguments.root else Path.cwd()
        verb = (
            f"review {arguments.review_command}"
            if arguments.command == "review"
            else arguments.command
        )
        admitted = self._admit_root(root, verb, workspace)
        desk = rework.Desk(
            workspace,
            root,
            self._how,
            workflow,
            self._home,
            self._review_log,
            toplevel=admitted.toplevel,
            reads=self._reads(),
            head=admitted.head,
        )
        size = self._declared_size(workflow, workspace)
        if arguments.command == "packet":
            return self._packet(desk, arguments, size)
        if arguments.review_command == "answer":
            return self._review_answer(desk, arguments, size)
        if arguments.review_command == "observation":
            return self._review_observation(desk, arguments)
        if arguments.review_command == "note":
            return self._review_note(desk, arguments)
        if arguments.review_command == "finding":
            return self._review_finding(desk, arguments)
        return self._verdict(desk, arguments, size)

    @staticmethod
    def _review_observation(desk: rework.Desk, arguments) -> int:
        event = rework.record_observation(desk, text=arguments.text)
        print(f"recorded observation {event.id}")
        return 0

    @staticmethod
    def _review_note(desk: rework.Desk, arguments) -> int:
        rework.record_note(
            desk,
            subject=arguments.subject,
            what=arguments.what,
            why=arguments.why,
            how=arguments.how,
            locator=arguments.locator,
        )
        print(f"recorded note for {arguments.subject}: it never blocks a verdict")
        return 0

    @staticmethod
    def _review_finding(desk: rework.Desk, arguments) -> int:
        event = rework.record_finding(
            desk,
            subject=arguments.subject,
            floor=arguments.floor,
            observation=arguments.observation,
            owner=arguments.owner,
            what=arguments.what,
            why=arguments.why,
            how=arguments.how,
            locator=arguments.locator,
        )
        print(
            f"recorded finding {event.id}: {event.floor}, owner {event.owner}, observation {event.observation}; it blocks the verdict for {event.subject}"
        )
        return 0

    @staticmethod
    def _review_answer(desk: rework.Desk, arguments, size) -> int:
        event = rework.record_answer(
            desk,
            CommandRunner(),
            subject=arguments.subject,
            question=arguments.question,
            answer=arguments.answer,
            locator=arguments.locator,
            expected=arguments.expected or "",
            observed=arguments.observed or "",
            red=arguments.red or "",
            reason=arguments.reason or "",
            remediation=arguments.remediation or "",
            stage=arguments.stage or "",
            mechanical=arguments.mechanical or "",
            kind=arguments.kind or "",
            size=None if size is None else str(size),
        )
        print(f"recorded answer {event.answer} to {event.question} for {event.subject}")
        return 0

    @staticmethod
    def _class_decision_limit(root: Path) -> tuple[int, str] | None:
        """The review limit when the project requires a class decision at it, else None.

        A configuration whose class decision cannot be read refuses the packet: the rule guards the review round limit, so
        it is never switched off with only a warning (t-0880, D8). The refusal propagates to the verb's refusal report.
        """
        if declared_tiers.review_class_decision_required(root, Path.home()):
            return Cli._review_limit(root)
        return None

    @staticmethod
    def _packet(desk: rework.Desk, arguments, size) -> int:
        rework.require_review_kind(desk, arguments.kind)
        target = Cli._packet_target(desk, arguments.out)
        per_slice = desk.workflow.size_rules.reviewed_per_slice(size)
        try:
            report = rework.freeze_candidate(
                desk,
                per_slice,
                arguments.class_decision,
                Cli._class_decision_limit(desk.root),
            )
        except rework.RuleRefusal as refusal:
            if refusal.rule is not None:
                print(refusal.rule)
            raise
        Cli._print_notes(report.notes)
        if report.rule is not None:
            print(report.rule, file=sys.stderr if arguments.out is not None else None)
        baseline = BaselineStore(desk.workspace).read()
        base = (
            f"{baseline.sha} (the pre-feature commit recorded at init)"
            if baseline.is_available
            else f"none recorded ({baseline.reason})"
        )
        names = review_questions.names_of(desk.workspace)
        production = review_questions.production_from(names)
        declared = request_lines(
            desk.request_text(), review_questions.changed_from(names)
        )
        lines = review_lines.packet_lines(
            report.packet,
            report.log,
            root=str(desk.root),
            workspace=str(desk.workspace.directory),
            base=base,
            size_line=candidate_size.size_line(report.packet.candidate, baseline),
            stale=report.stale,
            verdict_command=desk.verdict_line(report.packet.candidate),
            reviewer_scratch=desk.reviewer_scratch(),
            status=report.status,
            questions=review_questions.question_block(
                None if size is None else str(size),
                review_questions.lists_of_workspace(desk.workspace),
                production,
            ),
            derives_accepted=rework.derives_accepted(
                report.log,
                None if size is None else str(size),
                review_questions.lists_of_workspace(desk.workspace),
                production=production,
            ),
            could_not_verify=rework.could_not_verify(desk),
            answer_commands=desk.answer_lines(
                review_questions.asked_rows(
                    None if size is None else str(size),
                    review_questions.lists_of_workspace(desk.workspace),
                    production=production,
                ),
                report.packet.candidate,
            ),
            difference=slice_review.difference_lines(
                desk.root,
                slice_review.slices_under_review(
                    slice_state.read(desk.workspace), per_slice
                ),
                report.packet.candidate,
            ),
            declared=declared,
        )
        if target is None:
            for line in lines:
                print(line)
            return 0
        return Cli._write_packet(desk, target, arguments.out, lines)

    @staticmethod
    def _packet_target(desk: rework.Desk, out: str | None) -> Path | None:
        """The new file --out names, decided before anything is frozen. The parent is resolved for containment; the final name is
        judged as the entry it is, so a symbolic link there is refused rather than followed."""
        if out is None:
            return None
        from nwexpress.application.packet_file import (
            packet_file_refusal,
            unresolvable_refusal,
        )

        record = desk.workspace.directory.resolve()
        typed = Path(out)
        try:
            parent = typed.parent.resolve()
        except (RuntimeError, OSError) as error:
            raise unresolvable_refusal(
                out,
                error,
                free_how=Cli._free_how(desk),
                print_how=Cli._print_how(desk),
            ) from None
        target = parent / typed.name
        refusal = packet_file_refusal(
            out,
            target,
            record,
            parent_is_folder=target.parent.is_dir(),
            target_is_folder=target.is_dir() and not target.is_symlink(),
            exists=target.is_symlink() or target.exists(),
            reserved=frozenset(
                path.resolve()
                for path in (desk.workspace.review_path, desk.workspace.journal_path)
            ),
            writable=lambda: Cli._writable(target.parent),
            free_how=Cli._free_how(desk),
        )
        if refusal is not None:
            raise refusal
        return target

    @staticmethod
    def _free_how(desk: rework.Desk) -> str:
        """The packet command with the first packet-N.txt that is free in the record folder, or words when none of the first
        999 is free. Only the record folder is read."""
        record = desk.workspace.directory.resolve()
        for number in range(1, 1000):
            candidate = record / f"packet-{number}.txt"
            if not (candidate.is_symlink() or candidate.exists()):
                return Cli._packet_how(desk, str(candidate))
        return (
            f"choose a file name that does not exist in {record}, then run the packet command with --out set to that name "
            f"and the same --feature and --repo-root"
        )

    @staticmethod
    def _packet_how(desk: rework.Desk, out: str) -> str:
        return desk.how.command(
            "packet", "--kind", "review", "--out", out, *desk.how.run_args()
        )

    @staticmethod
    def _print_how(desk: rework.Desk) -> str:
        """The packet command that prints the packet and writes no file: the repair when the file system refuses a hard link."""
        return desk.how.command("packet", "--kind", "review", *desk.how.run_args())

    @staticmethod
    def _writable(folder: Path) -> OSError | None:
        """None when a file can be created in the folder: a probe file is made and removed at once. Otherwise the OSError the
        probe raised, so its errno can choose the repair. Called only for a folder inside the record folder."""
        import tempfile

        try:
            with tempfile.NamedTemporaryFile(dir=folder):
                return None
        except OSError as error:
            return error

    @staticmethod
    def _write_packet(
        desk: rework.Desk, target: Path, out: str, lines: tuple[str, ...]
    ) -> int:
        """Writes the packet to the new file, then prints where it went and the candidate it froze. The candidate is frozen before
        the file is written, so a failed write is refused with what remains and the repair for its cause."""
        from nwexpress.application.packet_file import (
            link_unsupported_refusal,
            write_failure_refusal,
            written_report,
        )
        from nwexpress.infrastructure.new_file import LinkUnsupported, write_new_file

        try:
            write_new_file(target, ("\n".join(lines) + "\n").encode("utf-8"))
        except LinkUnsupported as error:
            raise link_unsupported_refusal(
                error, out, print_how=Cli._print_how(desk)
            ) from None
        except OSError as error:
            raise write_failure_refusal(
                error,
                out,
                target_exists=target.is_symlink() or target.exists(),
                folder=target.parent,
                free_how=Cli._free_how(desk),
                retry_how=Cli._packet_how(desk, out),
            ) from None
        for line in written_report(out, lines):
            print(line)
        return 0

    @staticmethod
    def _review_limit(root: Path) -> tuple[int, str]:
        """Resolved before the verdict is written, so a refused configuration leaves the log as it was."""
        review_limit = declared_tiers.catalog_review()
        return review_limit.resolve(
            declared_tiers.review_rounds_declared(root, Path.home(), REPOSITORY),
            declared_tiers.review_rounds_declared(root, Path.home(), GLOBAL),
        )

    @staticmethod
    def _verdict(desk: rework.Desk, arguments, size) -> int:
        limit = Cli._review_limit(desk.root)
        report = rework.record_verdict(
            desk,
            arguments.reviewer,
            arguments.candidate,
            None if size is None else str(size),
        )
        Cli._print_notes(report.notes)
        log = review_store.read(desk.workspace)
        floors = {
            finding.id: finding
            for finding in log.findings_for(report.verdict.candidate)
        }
        if isinstance(report.derived, DerivedRejected):
            for question in report.derived.ids:
                if question in floors:
                    finding = floors[question]
                    print(
                        f"floor: {finding.id} {finding.floor} owner {finding.owner} observation {finding.observation}: {finding.what}"
                    )
                else:
                    print(f"no: {question}")
        if not isinstance(report.derived, DerivedIncomplete):
            for question in report.derived.unverified:
                print(
                    f"unverified: {question} (answered not-judged with its reason; it blocks nothing and is not a yes)"
                )
            for fix in report.derived.form_fixes:
                print(
                    f"form fix: {fix.question} at {fix.locator}: fix it in this lane (a change within 5 lines of the cited line); it blocks nothing and counts no round, and the step records once the fix is committed"
                )
        for line in review_lines.no_kind_lines(
            log.answers_for(report.verdict.candidate)
        ):
            print(line)
        for note in log.notes_for(report.verdict.candidate):
            print(f"note: {note.locator}: {note.what}")
        if report.repeated:
            print(
                f"verdict {report.verdict.describe()} is already recorded: nothing new was written"
            )
        else:
            print(f"recorded verdict {report.verdict.describe()}")
        print(review_lines.round_line(review_store.read(desk.workspace), *limit))
        return 0

    @staticmethod
    def _print_notes(notes: tuple[str, ...]) -> None:
        for note in notes:
            print(f"WARNING: {note}", file=sys.stderr)

    @staticmethod
    def _declared_size(schema: Mode, workspace: Workspace) -> Size | None:
        if not schema.sized:
            return None
        declaration = current_declaration(size_state(workspace))
        return None if declaration is None else declaration.size

    def _status_how(self) -> str:
        if self._identity is None:
            return self._how.command("--help")
        return self._how.command("status", *self._how.run_args())

    def refusal_report(self, error: Exception) -> ReportedRefusal:
        """The refusal a call ends with: the tool's own refusal, with the command line of its status when it names none; any
        other failure is reported as an unexpected failure."""
        if isinstance(error, Refusal):
            refusal = error if error.how else error.with_how(self._status_how())
        else:
            refusal = Refusal(
                refusal_id=RefusalId.UNEXPECTED_FAILURE,
                what=f"unexpected failure: {error}",
                why="the command stopped before finishing; a record is written only after every check has passed",
                how=self._status_how(),
            )
        return Cli._reported(refusal)

    @staticmethod
    def _reported(refusal: Refusal) -> ReportedRefusal:
        """A refusal as the shell prints it: its WHAT, WHY and HOW, the command line named when it has none, and its opt-out."""
        return ReportedRefusal(
            what=refusal.what,
            why=refusal.why,
            how=refusal.how or "<no command line available>",
            refusal_id=str(refusal.refusal_id),
            opt_out=refusal.opt_out,
        )


def main() -> None:
    """The console script `nwexpress`: one call of the tool with the process arguments."""
    raise SystemExit(Cli().run(sys.argv[1:]))

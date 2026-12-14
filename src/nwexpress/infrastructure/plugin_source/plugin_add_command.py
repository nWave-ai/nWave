"""The plugin add command: reads REPOSITORY, COMMIT and the approval flags, adds the plugin, and prints its lines or the refusal's defects.

The arguments are read to their values before anything runs: a reference that is not owner/name, a commit that is not 40
hexadecimal characters, an approval flag given alone, a digest that is not 64 hexadecimal characters, or a name the approver rule
refuses, is refused with its own WHAT, WHY and HOW line and nothing is fetched. An added plugin prints one stdout line naming the
plugin, its version, the change, the repository and commit, and the archive digest a person approves, then one line that says who
approved it and when, or the command that approves it; it exits 0. A refused add prints every defect on stderr, each as one WHAT,
WHY and HOW line, and exits 1.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.add_done import AddDone
from nwexpress.application.plugin_source.add_plugin import add_plugin
from nwexpress.application.plugin_source.add_ports import AddPorts
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.shown_name import shown_name
from nwexpress.domain.plugin_source.approval_request import ApprovalRequest
from nwexpress.domain.plugin_source.approver_name import (
    MAX_APPROVER_NAME_LENGTH,
    approver_name_of,
)
from nwexpress.domain.plugin_source.approving_command import approving_command
from nwexpress.domain.plugin_source.archive_digest import archive_digest_of_text
from nwexpress.domain.plugin_source.commit_id import commit_id_of
from nwexpress.domain.plugin_source.github_repository import github_repository_of
from nwexpress.infrastructure.plugin_source.defect_line import defect_line


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwexpress.application.plugin_source.account_copies import AccountCopies
    from nwexpress.application.plugin_source.approval_clock import ApprovalClock
    from nwexpress.application.plugin_source.archive_fetch import ArchiveFetch
    from nwexpress.application.plugin_source.host_skills import HostSkills
    from nwexpress.application.plugin_source.lock_store import LockStore


USAGE = (
    "nwave-ai plugin add OWNER/NAME COMMIT [--digest DIGEST --by NAME], with the full 40-character commit of the repository; "
    "--digest and --by are given together to approve the plugin"
)
_FLAGS = ("--digest", "--by")


def run_plugin_add(
    args: Sequence[str],
    *,
    fetch: ArchiveFetch,
    lock: LockStore,
    copies: AccountCopies,
    clock: ApprovalClock,
    skills: HostSkills,
) -> int:
    positional, flags = _split(args)
    if isinstance(flags, ManifestDefect):
        return _refuse(flags)
    if len(positional) != 2:
        return _refuse(
            ManifestDefect(
                what=f"nwave-ai plugin add takes two arguments, REPOSITORY and COMMIT, and got {len(positional)}",
                why="the add fetches the archive of one commit of one repository, and nothing else is fetched",
                how=f"run {USAGE}",
            )
        )
    repository = github_repository_of(positional[0])
    if repository is None:
        return _refuse(
            ManifestDefect(
                what=f"'{positional[0]}' is not a GitHub repository",
                why="the archive is fetched from one repository, named owner/name",
                how=f"run {USAGE}",
            )
        )
    commit = commit_id_of(positional[1])
    if commit is None:
        return _refuse(
            ManifestDefect(
                what=f"'{positional[1]}' is not a full 40-character commit",
                why="only a full commit names an archive that cannot change; a branch, a tag or a short hash can move",
                how=f"run {USAGE}",
            )
        )
    request = _request(flags)
    if isinstance(request, ManifestDefect):
        return _refuse(request)
    try:
        outcome = add_plugin(
            repository,
            commit,
            request,
            AddPorts(fetch=fetch, lock=lock, copies=copies, clock=clock, skills=skills),
        )
    except OSError as error:
        return _refuse(
            ManifestDefect(
                what=f"the plugin could not be written: {error}",
                why="the copy is installed first, then the lock is written, then the skills; a write that fails after the lock leaves the plugin locked with the skills the receipt names (nwave-ai plugin remove takes them away), and one that fails before it leaves a copy the lock does not record",
                how="remove the cause named in WHAT, then rerun the same nwave-ai plugin add command; to give the plugin up, run nwave-ai plugin remove NAME",
            )
        )
    if isinstance(outcome, AddDone):
        _print_done(outcome)
        return 0
    for defect in outcome.defects:
        print(defect_line(defect), file=sys.stderr)
    return 1


def _print_done(done: AddDone) -> None:
    print(
        f"{done.name.value} {done.version.value} {done.change} from {done.repository.reference} "
        f"at {done.commit.value}; archive digest {done.archive_digest.value}"
    )
    if done.approval is not None:
        print(f"approved by {done.approval.by.value} at {done.approval.at.value}")
        if done.skills_installed:
            print(
                f"skills installed in Claude Code: {', '.join(done.skills_installed)}"
            )
        if done.skills_kept:
            print(
                "kept, because a program may still hold the previous file open: "
                f"{', '.join(done.skills_kept)}; compare each with the new file and delete it when you are sure"
            )
        if done.skills_note is not None:
            print(done.skills_note)
        return
    print(
        "not approved: the plugin is not used until a named person approves its commit and digest. "
        "After you compare the digest with the one the author published, run:"
    )
    print(f"  {approving_command(done.repository, done.commit, done.archive_digest)}")


def _split(args: Sequence[str]) -> tuple[list[str], dict[str, str] | ManifestDefect]:
    """The positional arguments and the value of each approval flag, or the defect of a flag that is unknown, repeated or without a value."""
    positional: list[str] = []
    flags: dict[str, str] = {}
    pending: str | None = None
    for argument in args:
        if pending is not None:
            flags[pending] = argument
            pending = None
        elif argument in _FLAGS:
            if argument in flags:
                return positional, _flag_defect(f"{argument} is given twice")
            pending = argument
        elif argument.startswith("--"):
            return positional, _flag_defect(
                f"{shown_name(argument)} is not an option of the add"
            )
        else:
            positional.append(argument)
    if pending is not None:
        return positional, _flag_defect(f"{pending} has no value")
    return positional, flags


def _request(flags: dict[str, str]) -> ApprovalRequest | ManifestDefect | None:
    """The approval the flags ask for, None when neither flag is given, or the defect of a flag that stands alone or holds a refused value."""
    if not flags:
        return None
    if "--by" not in flags:
        return _flag_defect("--digest is given without --by")
    if "--digest" not in flags:
        return _flag_defect("--by is given without --digest")
    digest = archive_digest_of_text(flags["--digest"].lower())
    if digest is None:
        return _flag_defect(
            f"'{shown_name(flags['--digest'])}' is not an archive digest of 64 hexadecimal characters"
        )
    name = approver_name_of(flags["--by"])
    if name is None:
        return _flag_defect(
            f"the approver name '{shown_name(flags['--by'])}' is empty, longer than {MAX_APPROVER_NAME_LENGTH} characters, or holds a line break or a control character"
        )
    return ApprovalRequest(digest=digest, by=name)


def _flag_defect(what: str) -> ManifestDefect:
    return ManifestDefect(
        what=what,
        why="an approval is the archive digest and the name of the person who approves it, given together, and an add with a flag that cannot be read fetches and writes nothing",
        how=f"run {USAGE}",
    )


def _refuse(defect: ManifestDefect) -> int:
    print(defect_line(defect), file=sys.stderr)
    return 1

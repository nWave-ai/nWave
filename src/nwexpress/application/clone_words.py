"""The words of the lane open verb: each refusal the lane open returns, turned into the WHAT, WHY and HOW a person reads.

The decisions and the facts are nwcore's; the sentences are here, because the lane open verb is their owner. Hook and storage
refusals are worded by the modules that also serve the other verbs, so one sentence per refusal exists in the tool.
"""

from __future__ import annotations

import os
import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.lane.open.note_kind import NoteKind
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.text.printed_line import survives_printing
from nwexpress.application.commit_hooks import hook_refusal
from nwexpress.application.storage_guard import (
    storage_refusal_words,
    unverified_warning,
)
from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.lane.open.lane_note import LaneNote
    from nwcore.lane.open.lane_refused import LaneRefused


def free_name_beside(legacy: Path) -> Path:
    """The first name beside legacy that no entry holds: <name>.bak, then <name>.bak.2, and so on. Reads only; writes nothing."""
    candidate = legacy.with_name(f"{legacy.name}.bak")
    number = 2
    while os.path.lexists(candidate):
        candidate = legacy.with_name(f"{legacy.name}.bak.{number}")
        number += 1
    return candidate


HOOK_KINDS = frozenset(
    {
        RefusalKind.HOOKS_UNREADABLE,
        RefusalKind.HOOKS_INSTALLER_MISSING,
        RefusalKind.HOOKS_PATH_SET_AT_INSTALL,
        RefusalKind.HOOKS_INSTALL_FAILED,
        RefusalKind.HOOKS_NOT_WRITTEN,
    }
)
STORAGE_KINDS = frozenset(
    {RefusalKind.STORAGE_RAM_BACKED, RefusalKind.STORAGE_SPACE_LOW}
)


def clone_refusal(refused: LaneRefused, source: str) -> Refusal:
    """The refusal the lane open verb raises for a refusal of the lane open. source is the text the user gave --source."""
    kind = refused.kind
    if kind in HOOK_KINDS:
        return hook_refusal(refused)
    if kind in STORAGE_KINDS:
        return storage_refusal_words(
            refused,
            command="lane open",
            configuration=_configuration(refused),
            frees_with_reclaim=True,
        )
    return _worded(refused, source)


def clone_note(note: LaneNote) -> str:
    """The line the lane open verb prints for a note of a successful open."""
    if note.kind is NoteKind.FILESYSTEM_UNVERIFIED:
        return unverified_warning(note.fact("target"))
    if note.kind is NoteKind.LEGACY_FOLDER:
        return str(note.fact("line"))
    raise ValueError(
        f"WHAT: {note.kind.value} has no clone line. WHY: every note kind is worded. HOW: add its line."
    )


def _configuration(refused: LaneRefused) -> Path:
    return refused.fact("checkout").joinpath(*LOCATIONS.segments("configuration.file"))


def _worded(refused: LaneRefused, source: str) -> Refusal:
    kind = refused.kind
    if kind is RefusalKind.OPEN_LIMIT_HELD:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=refused.fact("what"),
            why=refused.fact("why"),
            how=refused.fact("how"),
        )
    if kind is RefusalKind.COUNTED_LANES_UNREADABLE:
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the lanes already open cannot be counted: {refused.fact('error')}",
            why="the open limit counts the worktrees and branches of the repository before a delivery worktree is made",
            how=f"check that git -C {source} worktree list --porcelain succeeds, then run the lane open command again",
        )
    if kind is RefusalKind.NOT_A_CHECKOUT:
        return Refusal(
            refusal_id=RefusalId.PART_INVALID,
            what=f"the repository {source} is not a git checkout",
            why="a delivery worktree is made from a repository on this machine, so the source must be its checkout",
            how="give the path of a git checkout with --repo-root, for example the repository root of your working copy",
        )
    if kind is RefusalKind.GIT_DIR_UNREADABLE:
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the git directory of {source} cannot be read: {refused.fact('error')}",
            why="the worktree is added to the repository that the common git directory names",
            how=f"check that git -C {source} rev-parse --git-common-dir succeeds, then run the lane open command again",
        )
    if kind is RefusalKind.BASE_UNRESOLVED:
        base = refused.fact("base")
        main = refused.fact("checkout")
        return Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"the base {base} names no commit of {main}",
            why="the delivery starts at the declared base commit, and a revision that names none cannot be checked out",
            how=f"give a revision of {main} that names a commit, for example --base HEAD, then run the lane open command again",
        )
    if kind is RefusalKind.DESTINATION_EXISTS:
        dest = refused.fact("destination")
        return Refusal(
            refusal_id=RefusalId.ALREADY_EXISTS,
            what=f"the destination {dest} already exists, so no delivery worktree can be made there",
            why="a delivery is made in a new folder; an existing folder may hold work that a worktree would not own",
            how=f"give a new feature with --feature, or remove {dest} after checking it with git -C {dest} status",
        )
    if kind is RefusalKind.STORAGE_SETTINGS:
        return Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=refused.fact("what"),
            why=refused.fact("why"),
            how=refused.fact("how"),
        )
    if kind is RefusalKind.LANE_FOLDER_EXISTS:
        folder = refused.fact("folder")
        return Refusal(
            refusal_id=RefusalId.ALREADY_EXISTS,
            what=f"the lane temporary folder {folder} already exists, so no lane of this name can own a new one",
            why="the folder belongs to the lane of that name; an earlier lane's folder may still hold bytes that no other lane may reuse",
            how=f"remove {folder} after checking it holds nothing to keep, or give the lane another feature with --feature, then run the lane open command again",
        )
    if kind is RefusalKind.HOOKS_PATH_UNREADABLE:
        main = refused.fact("main")
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"core.hooksPath of {main} cannot be read: {refused.fact('error')}",
            why="the trunk guard is written into the hook directory, and that directory is known only when git says whether core.hooksPath moves it",
            how=f"make git -C {main} config --get core.hooksPath succeed, then run the lane open command again",
        )
    if kind is RefusalKind.HOOKS_PATH_SET:
        main = refused.fact("main")
        value = refused.fact("value")
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the delivery cannot be made: core.hooksPath is set to {value}, so the trunk guard would be written into a hook directory the tool does not own",
            why="that directory can be shared with other repositories (a global setting shares it with every repository on the machine), and a guard written there makes git init and git clone fail for all of them",
            how=f"unset it with git -C {main} config --local --unset core.hooksPath, or git config --global --unset core.hooksPath, then run the lane open command again",
        )
    if kind is RefusalKind.GUARD_PLACE_UNREADABLE:
        main = refused.fact("main")
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the trunk guard cannot be placed for {main}: {refused.fact('error')}",
            why="without the hook directory the guard cannot be checked or written, and an unchecked guard is not a guard",
            how=f"make {main} a readable git repository (git -C {main} rev-parse --git-path hooks must succeed), then run the lane open command again",
        )
    if kind is RefusalKind.GUARD_FOREIGN:
        target = refused.fact("target")
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the reference-transaction hook {target} is not written by nwexpress, so the trunk guard is not installed",
            why="the project's own reference-transaction hook may enforce rules of its own, and replacing it would lose them",
            how=f"move {target} aside by hand if its rules are not needed, or keep it and enforce the trunk rule there; then run the lane open command again",
        )
    if kind is RefusalKind.LEGACY_OVERWRITE:
        hook = refused.fact("hook")
        legacy = Path(str(refused.fact("legacy")))
        free = free_name_beside(legacy)
        command = shlex.join(["mv", "--", str(legacy), str(free)])
        what = f"the lane open is refused: your commit hook {hook} would be moved onto {legacy}, which already holds other bytes"
        why = f"the installer would overwrite {legacy} when it moves your commit hook onto that name, and the bytes it holds would be lost"
        if not survives_printing(command):
            return Refusal(
                refusal_id=RefusalId.POLICY_REFUSED,
                what=what,
                why=why,
                how=f"move {legacy} to another name, or delete it after keeping a copy of its bytes, then run the lane open command again",
            )
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=what,
            why=why,
            how=f"move {legacy} to a free name with this command, then run the lane open command again: {command}; a person who cannot run it can instead move {legacy} to another name by hand, or delete it after keeping a copy of its bytes",
        )
    if kind is RefusalKind.HOOKS_CONTENTS_UNREADABLE:
        main = refused.fact("main")
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the commit hooks of {main} cannot be read: {refused.fact('error')}",
            why="the lane open records which commit-hook files existed before it, so that a refusal can remove only what it wrote",
            how=f"make git -C {main} rev-parse --git-path hooks succeed, then run the lane open command again",
        )
    if kind is RefusalKind.FOLDER_UNCREATABLE:
        folder = refused.fact("folder")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the lane temporary folder {folder} cannot be created: {refused.fact('error')}",
            why="test runs of the lane write into this folder, so the lane cannot start without it",
            how=f"make the parent of {folder} writable, or point HOME at a folder the account may write, then run the lane open command again",
        )
    if kind is RefusalKind.FOLDER_INSIDE_REPOSITORY:
        folder = refused.fact("folder")
        enclosing = refused.fact("enclosing")
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the lane temporary folder {folder} lies inside the repository {enclosing}, so git run from it would find that repository",
            why="a test that creates its own repository, or expects none, would see the project's repository instead of its own",
            how="point HOME at a folder that lies outside every git repository, then run the lane open command again",
        )
    if kind is RefusalKind.FOLDER_UNREMOVABLE:
        folder = refused.fact("folder")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the lane temporary folder {folder} could not be removed after the lane open was refused: {refused.fact('error')}",
            why="the folder keeps bytes on the shared volume, and a refused lane open must leave nothing behind",
            how=f"remove {folder} by hand after checking it, then run the lane open command again",
        )
    if kind is RefusalKind.WORKTREE_ADD_FAILED:
        dest = refused.fact("dest")
        branch = refused.fact("branch")
        base = refused.fact("base")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"git could not add the worktree {dest} on branch {branch} at {base}: {refused.fact('error')}",
            why="a delivery worktree needs a new branch of its own at the declared base; git refuses when the branch exists or the path is taken",
            how=f"give a feature whose branch lane/<feature> is not already a branch, or delete the stale branch {branch} after checking it with git branch --list, then run the lane open command again",
        )
    if kind is RefusalKind.ROLLBACK_STOPPED:
        dest = refused.fact("dest")
        main = refused.fact("main")
        branch = refused.fact("branch")
        relocated = next(
            (value for name, value in refused.facts if name == "relocated"), None
        )
        why = "the commit hooks or the worktree of the refused clone could not be removed, so something was left in place"
        if relocated is not None:
            moved = "; ".join(
                f"the installer moved your own commit hook to {legacy}; the commit hook at {runner} is the generated hook that runs it"
                for runner, legacy in relocated
            )
            why += f"; {moved}. The open did not remove either file and did not move your hook back"
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the rollback of the worktree {dest} stopped: {refused.fact('error')}",
            why=why,
            how=f"remove {dest} with git -C {main} worktree remove {dest}, and the branch {branch} with git -C {main} branch -d {branch}, then run the lane open command again",
        )
    if kind is RefusalKind.DESTINATION_UNRESOLVABLE:
        folder = refused.fact("folder")
        return Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the lane folder {folder} cannot be resolved to its real path: {refused.fact('error')}",
            why="the lane open reports the lane folder by its real path, and a path that cannot be resolved has none, so nothing is made",
            how=f"check that the parent of {folder} can be read, then run the lane open command again",
        )
    if kind is RefusalKind.GUARD_UNWRITABLE:
        main = refused.fact("main")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the trunk guard cannot be written in the hook directory of {main}: {refused.fact('error')}",
            why="without the guard an accidental trunk update from a delivery worktree is not refused",
            how=f"make the hook directory of {main} writable, then run the lane open command again",
        )
    if kind is RefusalKind.INSTALL_UNWRITABLE:
        main = refused.fact("main")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the trunk guard cannot be written in the hook directory of {main}: {refused.fact('error')}",
            why="without the guard an accidental trunk update from a delivery worktree is not refused, so the delivery is not made",
            how=f"make the hook directory of {main} writable, then run the lane open command again",
        )
    if kind is RefusalKind.EXCLUDE_UNWRITABLE:
        main = refused.fact("main")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the lanes folder cannot be excluded from the status of {main}: {refused.fact('error')}",
            why="a lane folder that is not excluded shows as untracked in the main checkout, and the lane open undoes its worktree and hooks rather than leave that",
            how=f"make {main}/.git/info/exclude writable, then run the lane open command again",
        )
    if kind is RefusalKind.WRITE_FAILED:
        step = refused.fact("step")
        error_type = refused.fact("type")
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the lane open stopped at its step {step} with an error of type {error_type}",
            why="the lane open rolls back every step it attempted before it reports a failure, so a step that raised leaves no folder, worktree, branch or hook file behind",
            how="run the lane open command again; if the same step fails again, report the step and the error type to the owner of the lane open",
        )
    if kind is RefusalKind.UNDO_UNAVAILABLE:
        main = refused.fact("main")
        platform = refused.fact("platform")
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"the lane open does not start on this platform ({platform}): the rename that undoes what it writes is missing, or refused, in the hook directory of {main}",
            why="a lane open that fails after it writes must remove what it wrote, and the removal needs a rename that refuses to replace an existing name; without one the removal could replace a file another actor placed",
            how="run the lane open on Linux with a kernel of version 3.15 or later and a C library with renameat2 (glibc 2.28 or later), from a local disk whose filesystem supports the no-replace flag (not a network share), or on macOS 10.12 or later, which has renamex_np; then run the lane open command again",
        )
    raise ValueError(
        f"WHAT: {kind.value} cannot come from the lane open verb. WHY: the lane open passes text arguments and a checkout. "
        "HOW: the lane open that returned it is not the lane open's own; route it to its own words."
    )

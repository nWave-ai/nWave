"""The write phase of a lane open over the system: one public method per step, in the order the open runs them.

Ownership is recorded here, right after a creating call returns success, together with the fingerprint that later identifies the
resource (resource_identity). A method that raises, or returns a Failure, records only what it established. Every public method
is a port method of the generated fault matrix (test_open_lane_replaced_owner.py and test_open_lane_write_envelope.py).
"""

from __future__ import annotations

import os
import sys
from functools import partial
from typing import TYPE_CHECKING

from nwcore.adapters.lane import hook_git as git_hooks
from nwcore.adapters.lane import trunk_guard as guard
from nwcore.adapters.lane import worktree_git
from nwcore.adapters.lane.lanes_exclude import ensure_info_folder, ensure_lanes_excluded
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.guard_foreign import GuardForeign
from nwcore.domain.lane.guard_outcome import GuardOutcome
from nwcore.domain.lane.guard_script import guard_content
from nwcore.domain.lane.hook_state import GENERATED_MARKER, HOOK_TYPES
from nwcore.lane.open import resource_identity as identity
from nwcore.lane.open.hook_report import HookReport
from nwcore.lane.open.records import exact_bool, exact_path_or, exact_value
from nwcore.lane.open.resource_identity import Resource
from nwcore.lane.open.system_ports import install_hooks
from nwcore.lane.open.write_refusals import (
    exclude_unwritable,
    folder_inside_repository,
    folder_uncreatable,
    guard_foreign,
    guard_place_unreadable,
    guard_unwritable,
    install_unwritable,
    worktree_failed,
)


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
    from nwcore.lane.open.lane_flavour import HookInstaller
    from nwcore.lane.open.write_ledger import WriteLedger
    from nwcore.lane.open.write_refusals import Failure


def _generated(content: bytes | None) -> bool:
    """True when a hook's bytes carry the generated marker: an earlier install of the generated hook."""
    return content is not None and GENERATED_MARKER in content


def _relocated(was: bytes | None, then: bytes | None, after: bytes | None) -> bool:
    """Class 4e, decided by content, never by the absence of a legacy file. The installer moved a user's hook when the legacy file
    now holds exactly the snapshot bytes of that hook (it overwrote any earlier legacy file). When the snapshot held no hook, it moved
    one when the installer wrote a legacy file that differs from the snapshot one (a hook that appeared in the installer window). An
    orphan legacy file that the installer step leaves unchanged is not a move."""
    if was is not None and not _generated(was):
        return after == was
    return was is None and after is not None and after != then


class LaneWrites:
    """The write phase of a lane open over the system, recording what each step makes into the ledger of the open.

    A method returns its value, or a Failure for an expected failure it names. An exception it raises is not caught here:
    the envelope rolls back what the ledger holds and reports it.
    """

    def __init__(self, ledger: WriteLedger) -> None:
        self._ledger = ledger

    def make_folder(self, folder: LaneTemporaryFolder) -> Failure | None:
        """Makes the lane temporary folder. On success the open owns the folder and records its fingerprint; a folder that
        already exists is refused and is not the open's."""
        try:
            exact_value(folder.path.mkdir(parents=True), type(None))
        except OSError as error:
            return partial(folder_uncreatable, folder.path, error)
        self._ledger.folder = folder
        self._ledger.folder_fingerprint = identity.capture(
            Resource("folder", folder.path)
        )
        return None

    def check_folder(self, folder: LaneTemporaryFolder) -> Failure | None:
        """Refuses the owned folder when a repository encloses it. The envelope removes the folder, since the open made it."""
        enclosing = exact_path_or(git_hooks.toplevel(folder.path), type(None))
        if enclosing is None:
            return None
        return partial(folder_inside_repository, folder.path, enclosing)

    def add_worktree(
        self,
        checkout: Path,
        dest: Path,
        branch: str,
        commit: str,
        base: str | None,
    ) -> Failure | None:
        """Adds the worktree and creates its branch in one git call (git worktree add -b). On success the open owns both and
        records their fingerprints; git refuses an existing branch or path, and then creates neither."""
        try:
            exact_value(
                worktree_git.add_worktree(checkout, dest, branch, commit), type(None)
            )
        except GitHooksError as error:
            return partial(worktree_failed, dest, branch, base, error)
        self._ledger.worktree_owned = True
        self._ledger.worktree_fingerprint = identity.capture(
            Resource("worktree", checkout / dest)
        )
        self._ledger.branch_owned = True
        self._ledger.branch_fingerprint = identity.capture(
            Resource("branch", checkout, branch)
        )
        return None

    def snapshot_hooks(self, checkout: Path) -> None:
        """Records the commit-hook files of the checkout and the bytes of each legacy sibling, before the installer runs; see
        write_ledger for why this is taken here, in the step just before the installer."""
        self._ledger.hooks_snapshot = exact_value(
            git_hooks.hook_file_contents(checkout), tuple
        )
        self._ledger.legacy_before = tuple(
            identity.legacy_bytes(identity.hook_path(checkout, name))
            for name in HOOK_TYPES
        )

    def install_hooks(
        self, checkout: Path, root: Path, installer: HookInstaller
    ) -> HookReport | Failure:
        """The commit hooks of root, through the module install_hooks; a write that raises an OSError is the unwritable
        refusal of the checkout. Whatever the installer left is recorded after it returns or raises."""
        try:
            return exact_value(install_hooks(root, installer), HookReport, partial)
        except OSError as error:
            return partial(install_unwritable, checkout, error)
        finally:
            self._record_hooks(checkout)

    def _record_hooks(self, checkout: Path) -> None:
        """Records what the installer step did to each commit hook. A hook the installer relocated (class 4e, by content: _relocated)
        is the runner of user content: it is kept and reported, not recorded. Otherwise a hook file the snapshot did not hold
        (created), or held without the generated marker (overwritten), is recorded as the open's when it now carries the generated
        marker. A hook unchanged by the installer, or one the snapshot already held as a generated hook, is not recorded. What this
        proves is limited: see design.md limit 6(xiii)."""
        before = self._ledger.hooks_snapshot
        legacy_then = self._ledger.legacy_before
        if before is None or legacy_then is None:
            return
        now = exact_value(git_hooks.hook_file_contents(checkout), tuple)
        legacy_now = tuple(
            identity.legacy_bytes(identity.hook_path(checkout, name))
            for name in HOOK_TYPES
        )
        for name, was, is_now, then, after in zip(
            HOOK_TYPES, before, now, legacy_then, legacy_now, strict=True
        ):
            place = identity.hook_path(checkout, name)
            if _relocated(was, then, after):
                self._ledger.hooks_relocated[name] = (place, identity.legacy_of(place))
                continue
            if is_now is None or was == is_now or _generated(was):
                continue
            fingerprint = identity.hook_fingerprint(place)
            if fingerprint is not None:
                self._ledger.hooks_created[name] = (place, fingerprint)

    def snapshot_guard(self, checkout: Path) -> None:
        """Records the content and mode of the trunk guard before the open writes it, when there is one."""
        target = exact_path_or(guard.guard_target(checkout))
        if not exact_bool(target.is_file(), "guard answer"):
            return None
        content = exact_value(target.read_bytes(), bytes)
        status = exact_value(target.stat(), os.stat_result)
        self._ledger.guard_before = (content, status.st_mode)
        return None

    def install_guard(self, checkout: Path) -> GuardOutcome | Failure:
        """Writes the trunk guard into the hook directory of the checkout. The open owns the guard only when the write changed
        it: INSTALLED or MIGRATED, and then records its fingerprint. CURRENT means the file already held the guard, so the open
        does not own it. Fails when the place is unknown, foreign or not writable."""
        try:
            target = exact_path_or(guard.guard_target(checkout))
        except GitHooksError as error:
            return partial(guard_place_unreadable, checkout, error)
        try:
            content = exact_value(guard_content(sys.executable), bytes)
            outcome = exact_value(guard.install_guard(target, content), GuardOutcome)
        except GuardForeign:
            return partial(guard_foreign, target, checkout)
        except OSError as error:
            return partial(guard_unwritable, checkout, error)
        if outcome in (GuardOutcome.INSTALLED, GuardOutcome.MIGRATED):
            self._ledger.guard_owned = True
            self._ledger.guard_path = target
            self._ledger.guard_fingerprint = identity.capture(Resource("guard", target))
        return outcome

    def exclude_lanes(self, checkout: Path, dest: Path) -> Failure | None:
        """Excludes the folder that holds the lane from the status of the checkout, so the worktree shows as no untracked
        path. It is the last write of the open, and nothing follows it that could fail, so it records nothing in the ledger:
        a failure here rolls back the worktree, the branch, the hooks and the guard that the earlier steps made. A worktree
        outside the checkout is not a lanes folder of it and needs no entry."""
        try:
            lane_path = dest.relative_to(checkout).as_posix()
        except ValueError:
            return None
        failure = ensure_info_folder(checkout)
        if failure is not None:
            return partial(exclude_unwritable, checkout, failure)
        error = ensure_lanes_excluded(checkout, lane_path)
        if error is None:
            return None
        return partial(exclude_unwritable, checkout, error)

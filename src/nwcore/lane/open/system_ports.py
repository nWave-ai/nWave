"""The effects of a lane open, the only module of the family that reads or writes a file, a process or the environment.

Reads run before the first write. Each returns the fact it read, or the refusal its failure makes. An exception a read raises
escapes with nothing written, so nothing needs undoing.

The write phase is LaneWrites (lane_writes.py): one public method per step, in the order the open runs them. A step returns None, or a
Failure when it fails in a way it names: the typed refusal of that failure is built after the rollback. A step does not catch
any other exception: the envelope of open_lane rolls back everything the open attempted and reports the exception as a write
failure. roll_back undoes each attempted step on its own and reports what it could not undo.

Every answer of a port passes through an exact-type validator (records, and checked_installer_result below) before any use.
"""

from __future__ import annotations

import shutil
import sys
from functools import partial
from typing import TYPE_CHECKING

from nwcore.adapters.lane import hook_git as git_hooks
from nwcore.adapters.lane import trunk_guard as guard
from nwcore.adapters.lane import worktree_git
from nwcore.adapters.lane.git_call import TIMEOUT_S
from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.domain.lane.branch import DeliveryBranch
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.git_unavailable import GitUnavailable
from nwcore.domain.lane.guard_foreign import GuardForeign
from nwcore.domain.lane.hook_file import HookFile
from nwcore.domain.lane.hook_outcome import HookOutcome
from nwcore.domain.lane.hook_plan import HookPlan
from nwcore.domain.lane.hook_state import (
    HOOK_TYPES,
    changed_names,
    classify,
    installed_outcome,
    is_installed,
    plan_hooks,
)
from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
from nwcore.domain.storage.legacy_lane_folder import LegacyLaneFolder
from nwcore.domain.storage.mount import Mount
from nwcore.domain.storage.policy import StoragePolicy
from nwcore.domain.storage.project_folder import ProjectFolder
from nwcore.domain.storage.verdict import FileSystemVerdict, filesystem_verdict
from nwcore.lane.open import file_claims
from nwcore.lane.open import resource_identity as identity
from nwcore.lane.open.hook_report import HookReport
from nwcore.lane.open.lane_refused import LaneRefused
from nwcore.lane.open.records import (
    exact_bool,
    exact_listing,
    exact_path_or,
    exact_value,
    safe_text,
    text_or_none,
)
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.lane.open.storage_facts import StorageFacts
from nwcore.storage.volume import free_bytes, mount_holding, nearest_existing


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from nwcore.lane.open.lane_flavour import HookInstaller, LaneFlavour
    from nwcore.lane.open.write_ledger import WriteLedger
    from nwcore.lane.open.write_refusals import Failure


# Reads. Each returns the fact it read, or the refusal its failure makes. A read runs before the first write.


def read_checkout(source: Path) -> Path | LaneRefused:
    """The main checkout of the repository source belongs to, or the refusal that says why there is none. git's answers
    are resolved by the hook_git and worktree_git helpers; an OSError from that resolution propagates, with nothing written."""
    top = exact_path_or(git_hooks.toplevel(source), type(None))
    if top is None:
        return LaneRefused(RefusalKind.NOT_A_CHECKOUT, (("source", source),))
    try:
        common = exact_path_or(worktree_git.common_directory(top))
    except GitHooksError as error:
        return LaneRefused(
            RefusalKind.GIT_DIR_UNREADABLE,
            (("source", source), ("error", safe_text(error))),
        )
    return common.parent


def resolve_folder(folder: Path) -> Path | LaneRefused:
    """The real path of the lane folder, or the refusal that says why it has none. It runs before the first write, so a
    refusal here has nothing to undo."""
    try:
        return exact_path_or(resolve_location(folder))
    except OSError as error:
        return LaneRefused(
            RefusalKind.DESTINATION_UNRESOLVABLE,
            (("folder", folder), ("error", safe_text(error))),
        )


def read_commit(checkout: Path, revision: object) -> str | None:
    """The commit the revision names in the checkout, or None when it names none. A revision that is not an exact text
    names no commit: it is never passed to git."""
    revision_text = text_or_none(revision)
    if revision_text is None:
        return None
    return exact_value(
        worktree_git.resolve_commit(checkout, revision_text), str, type(None)
    )


def read_project(checkout: Path) -> ProjectFolder:
    """The project folder of the repository the checkout belongs to: the folder its lanes are kept under."""
    return ProjectFolder.of(exact_path_or(worktree_git.common_directory(checkout)))


def read_volume(
    checkout: Path | None, target: Path, policy: StoragePolicy
) -> StorageFacts:
    """The mount of the folder target would be made in and its verdict under the policy. The free bytes are a separate
    read, made by read_free_bytes only when the storage decision reaches its space check."""
    probe = exact_path_or(nearest_existing(target))
    mount = exact_value(mount_holding(probe), Mount, type(None))
    verdict = exact_value(filesystem_verdict(mount, policy), FileSystemVerdict)
    return StorageFacts(
        checkout=checkout,
        target=target,
        probe=probe,
        mount=mount,
        verdict=verdict,
    )


def read_free_bytes(target: Path) -> int:
    """The free bytes of the volume that holds target."""
    return exact_value(free_bytes(target), int)


def legacy_warnings(
    cache: Path, lane: object, project: ProjectFolder
) -> tuple[str, ...]:
    """The report lines of every legacy folder that exists for this lane, one WHAT WHY HOW block each. Never removed.
    A lane that is not an exact text has no legacy folder to report: nothing is read for it."""
    lane_text = text_or_none(lane)
    if lane_text is None:
        return ()
    lines: list[str] = []
    for folder in LegacyLaneFolder.candidates(cache, lane_text, project):
        if exact_bool(folder.path.is_dir(), "legacy folder answer"):
            lines.extend(folder.report())
    return tuple(lines)


def read_hooks_path_refusal(checkout: Path) -> LaneRefused | None:
    """The refusal of a repository whose core.hooksPath would move the hook directory, or of one that cannot say."""
    try:
        value = exact_value(git_hooks.hooks_path_value(checkout), str, type(None))
    except GitHooksError as error:
        return LaneRefused(
            RefusalKind.HOOKS_PATH_UNREADABLE,
            (("main", checkout), ("error", safe_text(error))),
        )
    if value is None:
        return None
    return LaneRefused(
        RefusalKind.HOOKS_PATH_SET, (("main", checkout), ("value", safe_text(value)))
    )


def read_guard_refusal(checkout: Path) -> LaneRefused | None:
    """The refusal of a guard place that cannot be found or that holds a hook nwcore did not write, else None."""
    try:
        target = exact_path_or(guard.guard_target(checkout))
    except GitHooksError as error:
        return LaneRefused(
            RefusalKind.GUARD_PLACE_UNREADABLE,
            (("main", checkout), ("error", safe_text(error))),
        )
    try:
        exact_value(guard.check_guard(target, sys.executable), type(None))
    except GuardForeign:
        return LaneRefused(
            RefusalKind.GUARD_FOREIGN, (("target", target), ("main", checkout))
        )
    return None


def read_hooks_before(checkout: Path) -> tuple[bytes | None, ...] | LaneRefused:
    """The commit-hook files as they are before the open, so a refusal removes only what the open wrote."""
    try:
        return exact_value(git_hooks.hook_file_contents(checkout), tuple)
    except GitHooksError as error:
        return LaneRefused(
            RefusalKind.HOOKS_CONTENTS_UNREADABLE,
            (("main", checkout), ("error", safe_text(error))),
        )


def read_legacy_overwrite_refusal(checkout: Path) -> LaneRefused | None:
    """The refusal of a user's commit hook whose <name>.legacy holds other bytes, when the installer would move that hook onto it
    (card t-0705). The plan is the one the installer step takes, from the same hook states: only the INSTALL plan moves a hook.
    Both files are compared by their bytes, read here before any write; an absent legacy file or a name decides nothing."""
    declared = exact_bool(git_hooks.declares_hooks(checkout), "declared-hooks answer")
    hooks_path = exact_value(git_hooks.hooks_path_value(checkout), str, type(None))
    contents = exact_value(git_hooks.hook_file_contents(checkout), tuple)
    plan = plan_hooks(
        tuple(classify(content) for content in contents),
        declared=declared,
        hooks_path_set=hooks_path is not None,
        installer_available=exact_bool(
            git_hooks.installer_available(), "installer-available answer"
        ),
    )
    if plan is not HookPlan.INSTALL:
        return None
    for name, content in zip(HOOK_TYPES, contents, strict=True):
        if classify(content) is not HookFile.FOREIGN:
            continue
        place = identity.hook_path(checkout, name)
        legacy = identity.legacy_bytes(place)
        if legacy is None or legacy == content:
            continue
        return LaneRefused(
            RefusalKind.LEGACY_OVERWRITE,
            (("hook", place), ("legacy", identity.legacy_of(place))),
        )
    return None


def undo_capability(checkout: Path) -> LaneRefused | None:
    """None when this platform can undo the open's writes (a no-replace rename is available and refuses to replace); otherwise the
    refusal that stops the open before its first write, since a failure after that write could not be undone. A checkout whose hook
    directory cannot be read is not answered here: the planner's own refusal already covers it."""
    try:
        hooks = exact_path_or(git_hooks.hooks_directory(checkout))
    except GitHooksError:
        return None
    if exact_bool(file_claims.capable(hooks), "undo capability answer"):
        return None
    return LaneRefused(
        RefusalKind.UNDO_UNAVAILABLE,
        (("main", checkout), ("platform", safe_text(sys.platform))),
    )


# Deferred refusals. Each builds the refusal of an expected failure from the values it was given. A failure is built only
# after the rollback, so nothing here runs before what was attempted is undone.


def _folder_uncreatable(folder: Path, error: OSError) -> LaneRefused:
    return LaneRefused(
        RefusalKind.FOLDER_UNCREATABLE,
        (("folder", folder), ("error", safe_text(error))),
    )


def _folder_inside_repository(folder: Path, enclosing: Path) -> LaneRefused:
    return LaneRefused(
        RefusalKind.FOLDER_INSIDE_REPOSITORY,
        (("folder", folder), ("enclosing", enclosing)),
    )


def _worktree_failed(
    dest: Path, branch: str, base: str | None, error: GitHooksError
) -> LaneRefused:
    return LaneRefused(
        RefusalKind.WORKTREE_ADD_FAILED,
        (
            ("dest", dest),
            ("branch", branch),
            ("base", base),
            ("error", safe_text(error)),
        ),
    )


def _hooks_unreadable(root: Path, error: GitHooksError) -> LaneRefused:
    return LaneRefused(
        RefusalKind.HOOKS_UNREADABLE, (("root", root), ("error", safe_text(error)))
    )


def _hooks_path_set_at_install(root: Path, hooks_path: str | None) -> LaneRefused:
    value = "" if hooks_path is None else safe_text(hooks_path)
    return LaneRefused(
        RefusalKind.HOOKS_PATH_SET_AT_INSTALL, (("root", root), ("value", value))
    )


def _installer_missing(root: Path) -> LaneRefused:
    return LaneRefused(
        RefusalKind.HOOKS_INSTALLER_MISSING,
        (("root", root), ("interpreter", safe_text(sys.executable))),
    )


def _installer_answer_invalid(root: Path) -> LaneRefused:
    return LaneRefused(
        RefusalKind.HOOKS_INSTALL_FAILED,
        (
            ("root", root),
            ("last_line", "the installer returned no flag and no text"),
        ),
    )


def _install_failed(root: Path, last_line: str) -> LaneRefused:
    return LaneRefused(
        RefusalKind.HOOKS_INSTALL_FAILED, (("root", root), ("last_line", last_line))
    )


def _hooks_not_written(root: Path) -> LaneRefused:
    return LaneRefused(RefusalKind.HOOKS_NOT_WRITTEN, (("root", root),))


class SystemLaneReads:
    """The reads of one lane open over the system. The planner asks for each fact when its decision needs it, so a read is
    made only after every earlier refusal has been ruled out. The project folder is read once and kept for the reads that
    name it."""

    def __init__(self, checkout: Path, flavour: LaneFlavour) -> None:
        self._checkout = checkout
        self._flavour = flavour
        self._project: ProjectFolder | None = None

    def commit(self, revision: str | None) -> str | None:
        return exact_value(read_commit(self._checkout, revision), str, type(None))

    def destination_exists(self, destination: Path) -> bool:
        return exact_bool(destination.exists(), "destination answer")

    def counted_lanes(self, trunk: str) -> tuple | LaneRefused:
        """The worktree and branch facts the open limit counts lanes from, or the refusal that says git could not list them."""
        try:
            lane_facts = worktree_git.counted_lane_facts(self._checkout, trunk)
        except GitHooksError as error:
            return LaneRefused(
                RefusalKind.COUNTED_LANES_UNREADABLE,
                (("error", safe_text(error)),),
            )
        return exact_value(lane_facts, tuple, LaneRefused)

    def storage_policy(self) -> StoragePolicy | LaneRefused:
        return exact_value(
            self._flavour.storage(self._checkout), StoragePolicy, LaneRefused
        )

    def volume(self, target: Path, policy: StoragePolicy) -> StorageFacts:
        return exact_value(read_volume(self._checkout, target, policy), StorageFacts)

    def free_bytes(self, target: Path) -> int:
        return exact_value(read_free_bytes(target), int)

    def lane_folder(self, name: object) -> Path | None:
        """The lane temporary folder of the name, or None when the name is not an exact text: no folder is named by it."""
        name_text = text_or_none(name)
        if name_text is None:
            return None
        return LaneTemporaryFolder.for_lane(
            self._cache(), self._project_folder(), name_text
        ).path

    def folder_exists(self, folder: Path) -> bool:
        return exact_bool(folder.exists(), "folder answer")

    def hooks_path_refusal(self) -> LaneRefused | None:
        return exact_value(
            read_hooks_path_refusal(self._checkout), LaneRefused, type(None)
        )

    def guard_refusal(self) -> LaneRefused | None:
        return exact_value(read_guard_refusal(self._checkout), LaneRefused, type(None))

    def legacy_lines(self, name: object) -> tuple[str, ...]:
        """The legacy folder report of the name; a name that is not an exact text has none, and the project is not read."""
        if text_or_none(name) is None:
            return ()
        return exact_value(
            legacy_warnings(self._cache(), name, self._project_folder()), tuple
        )

    def hooks_before(self) -> tuple[bytes | None, ...] | LaneRefused:
        return exact_value(read_hooks_before(self._checkout), tuple, LaneRefused)

    def legacy_overwrite_refusal(self) -> LaneRefused | None:
        return exact_value(
            read_legacy_overwrite_refusal(self._checkout), LaneRefused, type(None)
        )

    def _project_folder(self) -> ProjectFolder:
        if self._project is None:
            self._project = exact_value(read_project(self._checkout), ProjectFolder)
        return self._project

    def _cache(self) -> Path:
        cache = self._flavour.cache
        if cache is None:
            raise ValueError(
                "WHAT: a lane folder is asked of a flavour with no cache folder. WHY: the destination layout keeps its "
                "lane temporary folder under the cache folder. HOW: declare the cache folder on the flavour."
            )
        return cache


# Undo. Each owned resource is undone on its own, after one question: resource_identity.still_ours, asked of the place the
# resource was created at. Nothing at the place is absent, which is not a mismatch: undo skips it, as the base does. Something
# at the place that is not the resource the open created is kept, and the refusal names it. A file (the trunk guard, a commit
# hook file) is undone by file_claims: its name is claimed by a rename before the question is asked, so no step writes through a
# name. A step that raises is recorded with its error, and the steps after it still run.

# A left entry: (what remains, why, the private names that hold an object, or the empty tuple).
Left = list[tuple[str, str, tuple[str, ...]]]


def _keep(left: Left, what: str, reason: str, held: tuple[str, ...] = ()) -> None:
    left.append((what, reason, held))


def _attempt(left: Left, what: str, step: Callable[[], None]) -> bool:
    """Runs one undo step. An exception of any type is recorded with its text, and the caller goes on with the next step."""
    try:
        step()
    except Exception as error:
        _keep(left, what, safe_text(error))
        return False
    return True


def _undo_owned(
    left: Left,
    what: str,
    resource: identity.Resource,
    fingerprint: tuple[object, ...] | None,
    undo: Callable[[], None],
) -> bool:
    """Undoes one owned resource that is not a file (a folder, a worktree, a branch) while it is still the one the open created.
    True when it is undone or absent; False when it is kept (named in left) or the undo raised (recorded in left)."""
    if not identity.present(resource):
        return True
    if not identity.still_ours(resource, fingerprint):
        _keep(left, what, file_claims.KEPT_REASON)
        return False
    return _attempt(left, what, undo)


def _undo_file(
    left: Left,
    what: str,
    path: Path,
    fingerprint: tuple[object, ...] | None,
    before: tuple[bytes, int] | None,
) -> bool:
    """Undoes one file the open created or overwrote, through file_claims. True when it is undone or absent. The kind of the
    file is its what: the trunk guard or the commit hooks."""
    try:
        remains = file_claims.undo(what, path, fingerprint, before)
    except Exception as error:
        _keep(left, what, safe_text(error))
        return False
    if remains is None:
        return True
    _keep(left, what, safe_text(remains.reason), remains.held)
    return False


def _remove_worktree(checkout: Path, dest: Path) -> None:
    exact_value(worktree_git.remove_worktree(checkout, dest), type(None))


def _delete_branch(checkout: Path, branch: str, commit: str) -> None:
    created = DeliveryBranch.admit(branch, frozenset())
    if isinstance(created, DeliveryBranch):
        exact_value(worktree_git.delete_branch(checkout, created, commit), type(None))


def _remove_folder(folder: LaneTemporaryFolder) -> None:
    exact_value(remove_lane_folder(folder), type(None))


def _describe(refusal: LaneRefused) -> str:
    """The kind and the facts of a refusal, as text: the fault that started a rollback, reported with the refusal it stopped."""
    parts = [refusal.kind.value]
    parts.extend(
        f"{safe_text(name)}={safe_text(value)}" for name, value in refusal.facts
    )
    return " ".join(parts)


RELOCATED_REASON = "your hook was moved to a .legacy file by the installer, and the file is left in place"


def _remains(what: str, held: tuple[str, ...]) -> str:
    return (
        f"{safe_text(what)} (held as {safe_text(', '.join(held))})"
        if held
        else safe_text(what)
    )


def roll_back(
    ledger: WriteLedger, cause: Callable[[], LaneRefused]
) -> LaneRefused | None:
    """Undoes what the ledger owns, newest first: the trunk guard, the commit hooks, the worktree, the branch, then the lane
    folder. None when every owned resource is undone or absent. Otherwise the ROLLBACK_STOPPED refusal names what remains, and
    carries the fault that started the rollback (cause) as a fact. A private name that holds an object is named in remains and
    in cause."""
    left: Left = []
    if ledger.guard_owned and ledger.guard_path is not None:
        _undo_file(
            left,
            "guard",
            ledger.guard_path,
            ledger.guard_fingerprint,
            ledger.guard_before,
        )
    for place, legacy in ledger.hooks_relocated.values():
        _keep(left, "hooks", RELOCATED_REASON, (safe_text(place), safe_text(legacy)))
    for place, fingerprint in ledger.hooks_created.values():
        _undo_file(left, "hooks", place, fingerprint, None)
    worktree_undone = True
    if ledger.worktree_owned:
        worktree_undone = _undo_owned(
            left,
            "worktree",
            identity.Resource("worktree", ledger.checkout / ledger.dest),
            ledger.worktree_fingerprint,
            partial(_remove_worktree, ledger.checkout, ledger.dest),
        )
    if ledger.branch_owned:
        if worktree_undone:
            _undo_owned(
                left,
                "branch",
                identity.Resource("branch", ledger.checkout, ledger.branch),
                ledger.branch_fingerprint,
                partial(_delete_branch, ledger.checkout, ledger.branch, ledger.commit),
            )
        elif identity.present(
            identity.Resource("branch", ledger.checkout, ledger.branch)
        ):
            _keep(left, "branch", "kept: its worktree remains")
    if ledger.folder is not None:
        _undo_owned(
            left,
            "folder",
            identity.Resource("folder", ledger.folder.path),
            ledger.folder_fingerprint,
            partial(_remove_folder, ledger.folder),
        )
    if not left:
        return None
    if (
        len(left) == 1
        and left[0][0] == "folder"
        and left[0][1] != file_claims.KEPT_REASON
    ):
        return LaneRefused(
            RefusalKind.FOLDER_UNREMOVABLE,
            (("folder", ledger.folder.path), ("error", left[0][1])),
        )
    remains = ", ".join(dict.fromkeys(_remains(what, held) for what, _, held in left))
    cause_text = _describe(cause())
    held_names = [name for _, _, names in left for name in names]
    if held_names:
        cause_text += " held=" + ", ".join(dict.fromkeys(held_names))
    relocated = tuple(
        (safe_text(place), safe_text(legacy))
        for place, legacy in ledger.hooks_relocated.values()
    )
    facts = (
        ("dest", ledger.dest),
        ("main", ledger.checkout),
        ("branch", ledger.branch),
        ("error", left[0][1]),
        ("remains", remains),
        ("cause", cause_text),
    )
    if relocated:
        facts += (("relocated", relocated),)
    return LaneRefused(RefusalKind.ROLLBACK_STOPPED, facts)


# Module-level writes that the clone's hook installer calls, outside the open.


def install_hooks(root: Path, installer: HookInstaller) -> HookReport | Failure:
    """Installs the commit hooks of a work tree that declares them; any other root is reported, never changed. An OSError
    from the write propagates. installer is the pre-commit install the composition root supplies: this module imports no
    default adapter."""
    try:
        inside = exact_bool(git_hooks.inside_work_tree(root), "work-tree answer")
        if not inside:
            return HookReport(HookOutcome.NOT_A_WORK_TREE)
        return _check_hooks(root, installer)
    except GitUnavailable:
        return HookReport(HookOutcome.GIT_UNAVAILABLE)
    except GitHooksError as error:
        return partial(_hooks_unreadable, root, error)


def _check_hooks(root: Path, installer: HookInstaller) -> HookReport | Failure:
    declared = exact_bool(git_hooks.declares_hooks(root), "declared-hooks answer")
    before = _hook_states(root) if declared else ()
    hooks_path = exact_value(git_hooks.hooks_path_value(root), str, type(None))
    hooks_dir = exact_path_or(git_hooks.hooks_directory(root))
    runnable = exact_value(git_hooks.runnable_hooks(hooks_dir), tuple)
    own_hooks = (not declared) and len(runnable) > 0
    plan = plan_hooks(
        before,
        declared=declared,
        hooks_path_set=hooks_path is not None,
        installer_available=exact_bool(
            git_hooks.installer_available(), "installer-available answer"
        ),
        own_hooks=own_hooks,
    )
    return _act_on_hooks(root, before, plan, hooks_path, installer)


def _act_on_hooks(
    root: Path,
    before: tuple[object, ...],
    plan: HookPlan,
    hooks_path: str | None,
    installer: HookInstaller,
) -> HookReport | Failure:
    if plan is HookPlan.NOT_DECLARED:
        return HookReport(HookOutcome.NOT_DECLARED)
    if plan is HookPlan.OWN_HOOKS:
        return HookReport(HookOutcome.OWN_HOOKS_PRESENT)
    if plan is HookPlan.IN_PLACE_HOOKS:
        return HookReport(
            HookOutcome.IN_PLACE_HOOKS_PRESENT,
            hooks_dir=exact_path_or(git_hooks.hooks_directory(root)),
        )
    if plan is HookPlan.ALREADY_INSTALLED:
        return HookReport(HookOutcome.ALREADY_INSTALLED)
    if plan is HookPlan.HOOKS_PATH_SET:
        return partial(_hooks_path_set_at_install, root, hooks_path)
    if plan is HookPlan.INSTALLER_MISSING:
        return partial(_installer_missing, root)
    return _install_hooks(root, before, installer)


def _install_hooks(
    root: Path, before: tuple[object, ...], installer: HookInstaller
) -> HookReport | Failure:
    snapshot = exact_value(git_hooks.hook_directory_contents(root), dict)
    result = checked_installer_result(installer(root, HOOK_TYPES, TIMEOUT_S))
    if result is None:
        return partial(_installer_answer_invalid, root)
    installed, output = result
    if not installed:
        return partial(_install_failed, root, _last_line(output))
    if not is_installed(_hook_states(root)):
        return partial(_hooks_not_written, root)
    hooks_dir = exact_path_or(git_hooks.hooks_directory(root))
    shared = exact_value(git_hooks.worktree_count(root), int) > 1
    after = exact_value(git_hooks.hook_directory_contents(root), dict)
    return HookReport(
        installed_outcome(before),
        hooks_dir=hooks_dir,
        shared=shared,
        changed=changed_names(snapshot, after),
    )


def checked_installer_result(outcome: object) -> tuple[bool, str] | None:
    """The flag and the output of the installer when it returned exactly a bool and an exact text; None otherwise."""
    if type(outcome) is not tuple or len(outcome) != 2:
        return None
    flag, output = outcome
    if type(flag) is not bool or type(output) is not str:
        return None
    return flag, output


def _hook_states(root: Path) -> tuple[object, ...]:
    contents = exact_value(git_hooks.hook_file_contents(root), tuple)
    return tuple(classify(content) for content in contents)


def _last_line(output: str) -> str:
    lines = [line for line in output.splitlines() if line.strip()]
    return lines[-1].strip() if lines else "no output"


def remove_lane_folder(folder: LaneTemporaryFolder) -> None:
    """Removes the lane folder, then its project folder when that is empty; raises OSError when a removal fails."""
    exact_value(shutil.rmtree(folder.path), type(None))
    project = folder.path.parent
    if not exact_listing(project.iterdir()):
        exact_value(project.rmdir(), type(None))

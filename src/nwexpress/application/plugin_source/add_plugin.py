"""The add of one plugin: read the lock, fetch the archive, unpack it, check it, plan the change, then install the copy and write the lock, then put the skills of an approved plugin in the host.

Every refusal is decided before the first effect, by the pure decision table, so a refused add leaves the account copy and the lock as they were. Only a plan
runs its effects, in this order: the copy is installed, then the lock is written; a crash between them leaves the two disagreeing,
which the loader refuses until the same add runs again. The one plugin check judges the unpacked folder; no rule about its files
is decided here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.add_done import AddDone
from nwexpress.application.plugin_source.add_refused import AddRefused
from nwexpress.application.plugin_source.fetch_failure import FetchFailure
from nwexpress.application.plugin_source.fetch_refused import FetchRefused
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.check_plugin_files import check_plugin_files
from nwexpress.domain.plugin_source.approval_time import approval_time_of
from nwexpress.domain.plugin_source.archive_digest import archive_digest_of
from nwexpress.domain.plugin_source.archive_unpack import unpack_plugin_archive
from nwexpress.domain.plugin_source.lock_entry import LockEntry
from nwexpress.domain.plugin_source.planned_add import PlannedAdd
from nwexpress.domain.plugin_source.refused_archive import RefusedArchive
from nwexpress.domain.plugin_source.refused_change import RefusedChange
from nwexpress.domain.plugin_source.refused_lock import RefusedLock
from nwexpress.domain.plugin_source.skill_install_plan import SkillInstallPlan
from nwexpress.domain.plugin_source.skills_not_installed import SkillsNotInstalled
from nwexpress.domain.plugin_source.tree_digest import tree_digest_of
from nwexpress.domain.refused_manifest import RefusedManifest


if TYPE_CHECKING:
    from nwexpress.application.plugin_source.add_ports import AddPorts
    from nwexpress.domain.plugin_source.approval_request import ApprovalRequest
    from nwexpress.domain.plugin_source.commit_id import CommitId
    from nwexpress.domain.plugin_source.github_repository import GithubRepository


def add_plugin(
    repository: GithubRepository,
    commit: CommitId,
    request: ApprovalRequest | None,
    ports: AddPorts,
) -> AddDone | AddRefused:
    current = ports.lock.read()
    if isinstance(current, RefusedLock):
        return AddRefused(current.defects)
    fetched = ports.fetch.fetch(repository, commit)
    if isinstance(fetched, FetchRefused):
        return AddRefused((_fetch_defect(fetched, repository, commit),))
    unpacked = unpack_plugin_archive(fetched)
    if isinstance(unpacked, RefusedArchive):
        return AddRefused(unpacked.defects)
    checked = check_plugin_files(unpacked.folder_contents())
    if isinstance(checked, RefusedManifest):
        return AddRefused(checked.defects)
    name = checked.manifest.name
    version = checked.manifest.version
    files = unpacked.byte_map()
    stamp = approval_time_of(ports.clock.now())
    if stamp is None:
        return AddRefused((_clock_defect(),))
    fetched_entry = LockEntry(
        repository=repository,
        commit=commit,
        version=version,
        archive_digest=archive_digest_of(fetched),
        tree_digest=tree_digest_of(files),
    )
    planned = PlannedAdd.decide(current, name, fetched_entry, request, stamp)
    if isinstance(planned, RefusedChange):
        return AddRefused(planned.defects)
    skills = checked.manifest.skills
    on_host = (
        SkillInstallPlan.decide(
            name.value,
            version.value,
            planned.entry.tree_digest.value,
            skills,
            files,
            ports.skills.view(name.value, skills),
        )
        if planned.entry.approval is not None
        else None
    )
    if isinstance(on_host, RefusedChange):
        return AddRefused(on_host.defects)
    lock_before = ports.lock.raw()
    ports.copies.hold(name, version)
    ports.copies.install(name, version, files)
    ports.lock.write(planned.lock)
    if isinstance(on_host, SkillInstallPlan):
        changed = ports.skills.install(on_host)
        if changed is not None:
            ports.lock.restore(lock_before)
            ports.copies.unhold(name, version)
            return AddRefused(changed.defects)
    ports.copies.release(name, version)
    return AddDone(
        repository=repository,
        commit=commit,
        name=name,
        version=version,
        change=planned.change,
        archive_digest=planned.entry.archive_digest,
        tree_digest=planned.entry.tree_digest,
        approval=planned.entry.approval,
        skills_installed=(
            on_host.final.skill_folders()
            if isinstance(on_host, SkillInstallPlan)
            else ()
        ),
        skills_note=on_host.reason if isinstance(on_host, SkillsNotInstalled) else None,
        skills_kept=(
            ports.skills.left_aside(name.value)
            if isinstance(on_host, SkillInstallPlan)
            else ()
        ),
    )


def _clock_defect() -> ManifestDefect:
    return ManifestDefect(
        what="the clock gave a time that is not an ISO 8601 time in UTC to the second",
        why="an approval is recorded with its time, and a time that cannot be read would make the lock unreadable; nothing was installed or recorded",
        how="check the system clock, then rerun the same nwave-ai plugin add command",
    )


def _fetch_defect(
    refused: FetchRefused, repository: GithubRepository, commit: CommitId
) -> ManifestDefect:
    if refused.failure is FetchFailure.COMMIT_NOT_FOUND:
        return ManifestDefect(
            what=f"the commit {commit.value} of {repository.reference} does not exist in the repository (the host answered {refused.detail})",
            why="the host answered that the commit or the repository is not found, so nothing was installed or recorded",
            how=f"rerun nwave-ai plugin add {repository.reference} with a full 40-character commit of that repository; a private repository is answered as not found too, and only public repositories are fetched",
        )
    if refused.failure is FetchFailure.TOO_LARGE:
        return ManifestDefect(
            what=f"the archive of the commit {commit.value} is larger than the limit ({refused.detail})",
            why="a plugin archive is read whole, so a larger one is refused before anything is written",
            how="publish the plugin in a repository whose archive of the commit is under 32 MiB",
        )
    return ManifestDefect(
        what=f"the repository host could not be reached for {repository.reference} ({refused.detail})",
        why="nothing was fetched, so nothing was installed or recorded",
        how="check the network and rerun the same nwave-ai plugin add command",
    )

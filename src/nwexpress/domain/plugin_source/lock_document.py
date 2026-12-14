"""The lock document: version 1, and plugins keyed by plugin name, each entry with five text fields and, once a person approved it, an approval.

document_of renders a lock as the plain document the file holds; lock_from_document reads a parsed document back to a lock and
refuses every defect of it at once. A rendering that reads back gives the same lock. The JSON text itself (sorted keys, indent,
the final newline) is written by the lock file adapter. The key of the plugins is the one plugins key of nwexpress's configuration
keys: the lock lists the same plugins the project key lists.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.configuration.keys import PLUGINS
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_name import PluginName, is_plugin_name
from nwexpress.domain.plugin_source.approval import Approval
from nwexpress.domain.plugin_source.approval_time import approval_time_of
from nwexpress.domain.plugin_source.approver_name import approver_name_of
from nwexpress.domain.plugin_source.archive_digest import archive_digest_of_text
from nwexpress.domain.plugin_source.commit_id import commit_id_of
from nwexpress.domain.plugin_source.github_repository import github_repository_of
from nwexpress.domain.plugin_source.lock_entry import LockEntry
from nwexpress.domain.plugin_source.plugin_lock import PluginLock
from nwexpress.domain.plugin_source.refused_lock import RefusedLock
from nwexpress.domain.plugin_source.tree_digest import tree_digest_of_text
from nwexpress.domain.plugin_version import PluginVersion, is_plugin_version


if TYPE_CHECKING:
    from typing import Any


LOCK_VERSION = 1
ENTRY_FIELDS = ("repository", "commit", "version", "archive_digest", "tree_digest")
APPROVAL = "approval"
APPROVAL_FIELDS = ("by", "at")
TOP_FIELDS = (PLUGINS, "version")


def document_of(lock: PluginLock) -> dict[str, Any]:
    return {
        "version": LOCK_VERSION,
        PLUGINS: {name.value: _entry_document(entry) for name, entry in lock.entries},
    }


def _entry_document(entry: LockEntry) -> dict[str, Any]:
    document: dict[str, Any] = {
        "repository": entry.repository.reference,
        "commit": entry.commit.value,
        "version": entry.version.value,
        "archive_digest": entry.archive_digest.value,
        "tree_digest": entry.tree_digest.value,
    }
    if entry.approval is not None:
        document[APPROVAL] = {
            "by": entry.approval.by.value,
            "at": entry.approval.at.value,
        }
    return document


def _read_approval(value: object) -> Approval | None:
    """The approval a lock entry holds, or None when the value is not a name and a time."""
    if not isinstance(value, dict) or set(value) != set(APPROVAL_FIELDS):
        return None
    by = approver_name_of(value["by"]) if isinstance(value["by"], str) else None
    at = approval_time_of(value["at"]) if isinstance(value["at"], str) else None
    return None if by is None or at is None else Approval(by=by, at=at)


def lock_from_document(document: object) -> PluginLock | RefusedLock:
    defects: list[ManifestDefect] = []
    if not isinstance(document, dict) or set(document) != set(TOP_FIELDS):
        return RefusedLock(
            (
                _defect(
                    "the lock is not an object with the keys plugins and version",
                    "a lock of this version holds exactly those two keys",
                    "rewrite the lock with nwave-ai plugin add, or repair its keys",
                ),
            )
        )
    if document["version"] != LOCK_VERSION:
        defects.append(
            _defect(
                f"the lock's version is {document['version']!r}, not {LOCK_VERSION}",
                "only a lock of this version is read",
                f"set the version to {LOCK_VERSION}, or rewrite the lock with nwave-ai plugin add",
            )
        )
    plugins = document[PLUGINS]
    if not isinstance(plugins, dict):
        defects.append(
            _defect(
                "the lock's plugins is not an object",
                "the plugins are keyed by plugin name",
                "make plugins an object keyed by plugin name",
            )
        )
        return RefusedLock(tuple(defects))
    entries: list[tuple[PluginName, LockEntry]] = []
    for name_text, entry_document in plugins.items():
        read = _read_entry(name_text, entry_document)
        if isinstance(read, ManifestDefect):
            defects.append(read)
        else:
            entries.append(read)
    if defects:
        return RefusedLock(tuple(defects))
    return PluginLock(tuple(sorted(entries, key=lambda pair: pair[0].value)))


def _read_entry(
    name_text: str, entry_document: object
) -> tuple[PluginName, LockEntry] | ManifestDefect:
    if not is_plugin_name(name_text):
        return _defect(
            f"the lock names the plugin '{name_text}', which is not a plugin name",
            "a plugin name is lowercase words joined by hyphens",
            "rename the plugin key in the lock to a plugin name",
        )
    if not isinstance(entry_document, dict) or set(entry_document) - {APPROVAL} != set(
        ENTRY_FIELDS
    ):
        return _defect(
            f"the lock entry of '{name_text}' does not hold the five fields {', '.join(ENTRY_FIELDS)} and at most an approval",
            "the entry records the source, the commit, the version and both digests, and the approval of the person who approved it",
            f"rewrite the entry of '{name_text}' with nwave-ai plugin add",
        )
    repository = github_repository_of(str(entry_document["repository"]))
    commit = commit_id_of(str(entry_document["commit"]))
    version = str(entry_document["version"])
    archive = archive_digest_of_text(str(entry_document["archive_digest"]))
    tree = tree_digest_of_text(str(entry_document["tree_digest"]))
    if (
        repository is None
        or commit is None
        or not is_plugin_version(version)
        or archive is None
        or tree is None
    ):
        return _defect(
            f"the lock entry of '{name_text}' holds a field that is not a valid value",
            "a repository is owner/name, a commit 40 hex characters, a version dotted digits, a digest 64 hex characters",
            f"rewrite the entry of '{name_text}' with nwave-ai plugin add",
        )
    approval = (
        _read_approval(entry_document[APPROVAL]) if APPROVAL in entry_document else None
    )
    if APPROVAL in entry_document and approval is None:
        return _defect(
            f"the approval of the lock entry of '{name_text}' is not a name and a time",
            "an approval holds the name of the person, one to 100 characters on one line, and a time in UTC to the second",
            f"rewrite the entry of '{name_text}' with nwave-ai plugin add, approving it with --digest and --by",
        )
    entry = LockEntry(
        repository=repository,
        commit=commit,
        version=PluginVersion(version),
        archive_digest=archive,
        tree_digest=tree,
        approval=approval,
    )
    return PluginName(name_text), entry


def _defect(what: str, why: str, how: str) -> ManifestDefect:
    return ManifestDefect(what=what, why=why, how=how)

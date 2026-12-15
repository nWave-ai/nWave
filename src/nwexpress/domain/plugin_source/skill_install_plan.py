"""The install of the skills of a plugin into a host: which files are written, what the receipt records, or why nothing is.

Pure. The plan is decided from the files of the plugin, the names of its skills and the view of the host, before any effect, so a
collision refuses the whole add before the copy, the lock or the host is written. A skill folder that exists is the plugin's own
only when the receipt of this plugin names it; any other existing folder is a collision, because it may be the user's. A file the
plan would overwrite is the plugin's own only when it is exactly what the receipt recorded (or already what the plan writes); a file
the user edited is the user's and the add is refused, as a removal keeps it. A skill the receipt names and the new version no longer
carries is stale: the install deletes its files while they are still what the receipt recorded and keeps the ones the user edited.
A host folder that does not exist means no skill is installed: the add still succeeds and the same add run again finishes the install.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.refused_change import RefusedChange
from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt
from nwexpress.domain.plugin_source.skills_not_installed import SkillsNotInstalled


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_source.host_skills_view import HostSkillsView


@dataclass(frozen=True)
class SkillInstallPlan:
    writes: tuple[tuple[str, bytes], ...]
    receipt: SkillReceipt
    final: SkillReceipt
    stale: tuple[tuple[str, str], ...]
    expected: tuple[tuple[str, str | None], ...]
    new_folders: tuple[str, ...]
    previous: SkillReceipt | None

    def final_without(self, deleted: frozenset[str]) -> SkillReceipt:
        """The receipt that holds the new files and the stale ones the install did not delete."""
        kept = tuple(item for item in self.stale if item[0] not in deleted)
        return SkillReceipt(
            plugin=self.final.plugin,
            version=self.final.version,
            tree_digest=self.final.tree_digest,
            files=tuple(sorted(self.final.files + kept)),
        )

    @staticmethod
    def decide(  # noqa: PLR0913 - one value per fact of the install: the plugin identity, its skills and files, and the host
        plugin: str,
        version: str,
        tree_digest: str,
        skills: tuple[str, ...],
        files: Mapping[str, bytes],
        host: HostSkillsView,
    ) -> SkillInstallPlan | SkillsNotInstalled | RefusedChange | None:
        """None when the plugin carries no skill and holds none; otherwise the plan, the reason nothing is written, or the refusal."""
        if not skills and host.receipt is None:
            return None
        if host.refusal is not None:
            return _unusable(host.refusal)
        if not host.host_folder_exists:
            return SkillsNotInstalled(
                reason="no Claude Code folder was found, so no skill was installed; run the same nwave-ai plugin add command again once Claude Code is set up"
            )
        recorded = dict(host.receipt.files) if host.receipt else {}
        owned = set(host.receipt.skill_folders()) if host.receipt else set()
        collisions = [
            skill
            for skill in skills
            if skill in host.existing_skill_folders and skill not in owned
        ]
        if collisions:
            return _collision(plugin, host, collisions[0])
        writes: list[tuple[str, bytes]] = []
        for skill in skills:
            prefix = f"skills/{skill}/"
            writes += [
                (f"{skill}/{name.removeprefix(prefix)}", data)
                for name, data in sorted(files.items())
                if name.startswith(prefix)
            ]
        digests = tuple(
            (path, hashlib.sha256(data).hexdigest()) for path, data in writes
        )
        edited = [
            path
            for path, sha in digests
            if host.file_digests.get(path) not in (None, sha, recorded.get(path))
        ]
        if edited:
            return _edited(host, edited)
        written = {path for path, _ in digests}
        stale = tuple(
            (path, sha) for path, sha in sorted(recorded.items()) if path not in written
        )
        final = SkillReceipt(plugin, version, tree_digest, digests)
        return SkillInstallPlan(
            writes=tuple(writes),
            receipt=SkillReceipt(
                plugin, version, tree_digest, tuple(sorted(digests + stale))
            ),
            final=final,
            stale=stale,
            expected=tuple((path, host.file_digests.get(path)) for path, _ in digests),
            new_folders=tuple(
                skill for skill in skills if skill not in host.existing_skill_folders
            ),
            previous=host.receipt,
        )


def _unusable(refusal: str) -> RefusedChange:
    return RefusedChange(
        (
            ManifestDefect(
                what=refusal,
                why="the skills of this plugin are written below the Claude Code folder, and a relative path would put them in whatever folder the command runs in; nothing was written",
                how="set CLAUDE_CONFIG_DIR to an absolute path, or unset it to use .claude in your home, then run the same nwave-ai plugin add command again",
            ),
        )
    )


def _collision(plugin: str, host: HostSkillsView, skill: str) -> RefusedChange:
    return RefusedChange(
        (
            ManifestDefect(
                what=f"the skill folder {host.skills_folder}/{skill} already exists and no receipt of the plugin '{plugin}' names it",
                why="a folder that is not the plugin's may be your own skill, and an install never overwrites it; nothing was written",
                how=f"move or delete {host.skills_folder}/{skill}, or ask the author of the plugin for another prefix, then run the same nwave-ai plugin add command again",
            ),
        )
    )


def _edited(host: HostSkillsView, paths: list[str]) -> RefusedChange:
    named = ", ".join(f"{host.skills_folder}/{path}" for path in paths)
    return RefusedChange(
        (
            ManifestDefect(
                what=f"the add would overwrite a file that is no longer what the plugin wrote: {named}",
                why="a file you edited, or wrote beside the plugin's own, is yours: an install never overwrites it, as a removal keeps it; nothing was written",
                how=f"move or delete {named}, or keep your copy elsewhere, then run the same nwave-ai plugin add command again",
            ),
        )
    )

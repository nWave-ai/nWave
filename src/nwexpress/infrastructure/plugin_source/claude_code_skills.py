"""The adapter of the skills of a plugin in Claude Code: the skills folder of its configuration, and the receipt of each plugin beside it.

The configuration folder is named the way the installer of nWave names it (the installer scripts live outside this package and are
not imported): the folder the caller resolved; the CLI resolves it by the one rule of nwave_ai.platform.locations (an absolute CLAUDE_CONFIG_DIR, else .claude in
the account home, a relative value refused). The host exists when that folder exists; the adapter never creates it. It writes and deletes only below the skills folder of that configuration: a path that leaves it is
refused with a ValueError, whatever asked. The receipt is written before the files it names, so an interrupted install leaves a
receipt that names files not yet written, which the same add run again finishes; the receipt is deleted last by a removal.
"""

from __future__ import annotations

import hashlib
import os
import secrets
from typing import TYPE_CHECKING

from nwcore.adapters.atomic_writes import write_atomic
from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.host_skills_view import HostSkillsView
from nwexpress.domain.plugin_source.refused_change import RefusedChange
from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.plugin_source.skill_install_plan import SkillInstallPlan


class ClaudeCodeSkills:
    def __init__(self, config: Path | None, refusal: str | None = None) -> None:
        """config is the Claude Code folder; None with a refusal means the folder was refused, and the adapter then reads and writes nothing."""
        self._config = config
        self._skills = config / "skills" if config is not None else None
        self._refusal = refusal

    def refusal(self) -> str | None:
        return self._refusal

    def view(self, plugin: str, skills: tuple[str, ...]) -> HostSkillsView:
        if self._skills is None or self._config is None:
            return HostSkillsView(
                host_folder_exists=False,
                existing_skill_folders=frozenset(),
                file_digests={},
                receipt=None,
                skills_folder="",
                refusal=self._refusal,
            )
        receipt = self.receipt_of(plugin)
        folders = set(skills) | (set(receipt.skill_folders()) if receipt else set())
        existing = {folder for folder in folders if (self._skills / folder).is_dir()}
        digests = {
            f"{folder}/{entry.name}": hashlib.sha256(entry.read_bytes()).hexdigest()
            for folder in sorted(existing)
            for entry in sorted((self._skills / folder).iterdir())
            if entry.is_file() and not entry.is_symlink()
        }
        return HostSkillsView(
            host_folder_exists=self._config.is_dir(),
            existing_skill_folders=frozenset(existing & set(skills)),
            file_digests=digests,
            receipt=receipt,
            skills_folder=str(self._skills),
        )

    def receipt_of(self, plugin: str) -> SkillReceipt | None:
        if self._skills is None:
            return None
        path = self._receipt_path(plugin)
        if not path.is_file():
            return None
        return SkillReceipt.parse(path.read_bytes())

    def install(self, plan: SkillInstallPlan) -> RefusedChange | None:
        """Writes the receipt first, then the folders and files. When the host changed since the plan was decided it takes back the folders
        and files this install created, puts the previous receipt back and refuses, naming the path. A file this install had already replaced
        keeps its new bytes. A file the install overwrites is moved aside and checked first, then the new one is linked in: a user's edit is
        never replaced, and what was moved aside is kept when it cannot be put back. A file this install created is taken back only while it
        still holds the bytes this install wrote; one the user changed since stays and is named."""
        self._write(self._receipt_path(plan.receipt.plugin), plan.receipt.to_bytes())
        folders: list[Path] = []
        files: list[tuple[Path, str]] = []
        refused = self._write_all(plan, folders, files)
        if refused is not None:
            path, kept = refused
            left = self._undo(plan, folders, files)
            return _changed(path, kept, left)
        deleted = self._delete_stale(plan)
        if plan.stale:
            self._write(
                self._receipt_path(plan.receipt.plugin),
                plan.final_without(deleted).to_bytes(),
            )
        return None

    def _write_all(
        self,
        plan: SkillInstallPlan,
        folders: list[Path],
        files: list[tuple[Path, str]],
    ) -> tuple[Path, Path | None] | None:
        for folder in plan.new_folders:
            path = self._root() / folder
            try:
                path.mkdir(exist_ok=False)
            except FileExistsError:
                return path, None
            folders.append(path)
        expected = dict(plan.expected)
        for relative, data in plan.writes:
            path = self._inside(relative)
            placed, kept = self._place(path, data, expected[relative])
            if not placed:
                return path, kept
            if expected[relative] is None:
                files.append((path, hashlib.sha256(data).hexdigest()))
        return None

    def found(self, paths: tuple[str, ...]) -> dict[str, bytes | None]:
        result: dict[str, bytes | None] = {}
        for relative in paths:
            path = self._inside(relative)
            result[relative] = path.read_bytes() if path.is_file() else None
        return result

    def left_aside(self, plugin: str) -> tuple[str, ...]:
        """The moved-aside, staging and kept copies of files in the skill folders of the receipt of plugin, as SKILL-FOLDER/FILE names."""
        receipt = self.receipt_of(plugin)
        if receipt is None or self._skills is None:
            return ()
        return _left_in(self._skills, receipt.skill_folders())

    def remove(self, plugin: str, paths: tuple[str, ...]) -> tuple[str, ...]:
        """Deletes the files of the receipt that the caller names, each one only while it still holds the bytes the receipt recorded, then the
        receipt. A file that changed after the caller read it stays and is named. A staging file or a moved-aside copy of the previous version of
        one of them, left by an install, is not deleted: the removal cannot tell it from a file of the user's, so its name is returned."""
        receipt = self.receipt_of(plugin)
        recorded = dict(receipt.files) if receipt is not None else {}
        folders: list[str] = []
        changed: list[str] = []
        for relative in paths:
            path = self._inside(relative)
            sha = recorded.get(relative)
            left = (
                self._delete_checked(path, sha, absent_is_left=True)
                if sha is not None
                else path
            )
            if left is not None:
                changed.extend((relative, f"{left.parent.name}/{left.name}"))
            if path.parent.name not in folders:
                folders.append(path.parent.name)
        names = sorted(set(_left_in(self._root(), tuple(folders)) + tuple(changed)))
        for folder in folders:
            self._remove_if_empty(self._root() / folder)
        self._receipt_path(plugin).unlink(missing_ok=True)
        return tuple(names)

    def _root(self) -> Path:
        if self._skills is None:
            raise ValueError(
                "the Claude Code folder was refused: nothing is read or written"
            )
        return self._skills

    def _receipt_path(self, plugin: str) -> Path:
        return self._root() / f".nwave-plugin-{plugin}.json"

    def _inside(self, relative: str) -> Path:
        parts = relative.split("/")
        if len(parts) != 2 or any(part in ("", ".", "..") for part in parts):
            raise ValueError(f"not a path inside the skills folder: {relative!r}")
        return self._root().joinpath(*parts)

    def _remove_if_empty(self, folder: Path) -> None:
        if (
            folder.parent == self._root()
            and folder.is_dir()
            and not any(folder.iterdir())
        ):
            folder.rmdir()

    def _digest(self, path: Path) -> str | None:
        if not path.is_file() or path.is_symlink():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def _place(
        self, path: Path, data: bytes, expected: str | None
    ) -> tuple[bool, Path | None]:
        """Places one file only if the host still holds what the plan saw there; returns whether it did, and a copy of the user's that it kept aside.

        A new file is staged and hard-linked, so nothing is replaced. A file that exists is moved aside (one atomic rename), its sha256 is
        checked, and the new file is linked in; if the sha256 is not the expected one, or someone created the path in between, the moved
        file is put back, or kept where it is and named when it cannot be. The moved file is NEVER deleted: a program that still holds it
        open can write to it after any check, and a deleted file takes those bytes with it. It stays beside the new file under a name that
        is new each time, and the caller names it. The staging file is created exclusively under a new name each time, so a file of the
        user's with a name like it is never written or deleted.
        """
        if expected is not None and (path.is_symlink() or not path.is_file()):
            return False, None
        staging = _unique_sibling(path, "staging")
        descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            staging.chmod(0o644)
            if expected is None:
                return self._link(staging, path), None
            aside = _unique_sibling(path, "old")
            try:
                path.rename(aside)
            except FileNotFoundError:
                return False, None
            held = _sha_of(aside)
            if held is None or held not in (expected, hashlib.sha256(data).hexdigest()):
                return False, self._put_back(aside, path)
            if held == hashlib.sha256(data).hexdigest():
                kept = self._put_back(aside, path)
                return kept is None, kept
            if not self._link(staging, path):
                return False, aside
            return True, None
        finally:
            staging.unlink(missing_ok=True)

    @staticmethod
    def _link(source: Path, target: Path) -> bool:
        try:
            target.hardlink_to(source)
        except FileExistsError:
            return False
        return True

    def _put_back(self, aside: Path, path: Path) -> Path | None:
        """Gives a file moved aside its name again; the aside path when the name was taken meanwhile or the file cannot be linked, and the file stays where it is."""
        try:
            linked = self._link(aside, path)
        except OSError:
            return aside
        if linked:
            aside.unlink(missing_ok=True)
            return None
        return aside

    def _delete_checked(
        self, path: Path, sha: str, *, absent_is_left: bool = False
    ) -> Path | None:
        """Deletes path only while it holds sha. The file is moved to a new name first and its sha256 is read there, so a write made at any time before
        the move is seen; a file that changed is put back (or kept under the new name when its own name was taken) and returned. None means the file
        was deleted; with absent_is_left a file that was not there to delete is returned too, so a caller that reports what it deleted never lists it.
        The instant between that second reading and the unlink is a limit no program that deletes a file can close: a program that writes through a
        descriptor it holds open in that instant loses those bytes."""
        if path.is_symlink() or not path.is_file():
            present = path.exists() or path.is_symlink()
            return path if (present or absent_is_left) else None
        gone = _unique_sibling(path, "gone")
        try:
            path.rename(gone)
        except FileNotFoundError:
            return path if absent_is_left else None
        if not gone.is_symlink() and gone.is_file() and _sha_of(gone) == sha:
            gone.unlink(missing_ok=True)
            return None
        kept = self._put_back(gone, path)
        return path if kept is None else kept

    def _delete_stale(self, plan: SkillInstallPlan) -> frozenset[str]:
        """A file the new version no longer has is deleted only while it is still what the receipt wrote."""
        deleted: set[str] = set()
        for relative, sha in plan.stale:
            path = self._inside(relative)
            if self._digest(path) == sha:
                if self._delete_checked(path, sha) is None:
                    self._remove_if_empty(path.parent)
                    deleted.add(relative)
            elif not path.is_file():
                deleted.add(relative)
        return frozenset(deleted)

    def _undo(
        self,
        plan: SkillInstallPlan,
        folders: list[Path],
        files: list[tuple[Path, str]],
    ) -> tuple[Path, ...]:
        """Takes back what this install created and returns the created files it left because they no longer hold what it wrote. A folder
        that holds anything else now stays, and the receipt goes back in every case."""
        left: list[Path] = []
        try:
            for made, sha in files:
                kept = self._delete_checked(made, sha)
                if kept is not None:
                    left.append(kept)
            for made in reversed(folders):
                try:
                    made.rmdir()
                except OSError:
                    continue
        finally:
            self._restore(plan)
        return tuple(left)

    def _restore(self, plan: SkillInstallPlan) -> None:
        if plan.previous is None:
            self._receipt_path(plan.receipt.plugin).unlink(missing_ok=True)
        else:
            self._write(
                self._receipt_path(plan.receipt.plugin), plan.previous.to_bytes()
            )

    @staticmethod
    def _write(path: Path, data: bytes) -> None:
        write_atomic(path, data, mode=0o644)


def _unique_sibling(path: Path, kind: str) -> Path:
    """A name beside path that nothing holds: a fresh random name each time, so a file of the user's is never at it."""
    while True:
        candidate = path.with_name(f".{path.name}.nwave-{kind}-{secrets.token_hex(8)}")
        if not os.path.lexists(candidate):
            return candidate


def _left_in(skills: Path, folders: tuple[str, ...]) -> tuple[str, ...]:
    """The staging files and moved-aside copies an install left in the named skill folders, and any file of the user's with a name made like them, as SKILL-FOLDER/FILE."""
    names: list[str] = []
    for folder in sorted(set(folders)):
        where = skills / folder
        if not where.is_dir():
            continue
        names.extend(
            f"{folder}/{entry.name}"
            for entry in sorted(where.iterdir())
            if entry.name.startswith(".")
            and ".nwave-" in entry.name
            and entry.is_file()
        )
    return tuple(names)


def _sha_of(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _changed(
    path: Path,
    kept: Path | None,
    left: tuple[Path, ...] = (),
) -> RefusedChange:
    kept_text = (
        f"; the file that was at that path is kept at {kept}, move it back or compare it before you delete it"
        if kept is not None
        else ""
    )
    left_text = (
        "; these files this install had created were left in place because their content changed after it wrote them: "
        + ", ".join(str(item) for item in left)
        if left
        else ""
    )
    return RefusedChange(
        (
            ManifestDefect(
                what=f"{path} changed while the skills were being installed{kept_text}{left_text}",
                why="something else wrote there between the check and the write, and an install never overwrites what it did not write; the files and folders this install had created were taken back, the receipt is as it was and the lock and the copy are as they were (a file this install had already replaced keeps its new bytes, and the same add finishes it)",
                how=f"look at {path}, move it if it is yours, then run the same nwave-ai plugin add command again",
            ),
        )
    )

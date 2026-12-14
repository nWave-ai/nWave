"""Commit facts of the change, read with git: the lane's commits oldest first, the files one commit touches, and a commit's
tree exported to a directory so that a command can run against it.

Every failure raises GitDiffError with the reason; nothing is returned as an empty fact. The lane's commits exclude the
trunk's commits only when the trunk is known: the trunk name comes from the configured reader the caller passes (it raises
TrunkUndetermined when the name cannot be read). When it is not known, the lane's commits are every commit from BASE to
HEAD, and the range says why.
"""

from __future__ import annotations

import io
import shutil
import tarfile
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane.git_fact import read_git
from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.diff_facts import nonblank_lines
from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.domain.lane.lane_range import LaneRange
from nwcore.domain.lane.trunk_undetermined import TrunkUndetermined


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.lane.git_completed import GitCompleted


class GitRefs:
    def __init__(
        self,
        top: str,
        base: str,
        *,
        configured: Callable[[Path, Path], str | None],
        primary: Path | None = None,
    ) -> None:
        self._top = top
        self._base = base
        self._configured = configured
        self._primary = primary

    @refused_by_value
    def lane_range(self, home: Path) -> LaneRange:
        """The lane's commits: BASE to HEAD minus the commits the trunk holds when the trunk is known.

        The trunk is the branch that lanes.trunk names (see trunk_commit). When the trunk is unknown, every commit from
        BASE to HEAD is returned and unknown_trunk states the reason. Git failures other than an unknown trunk still raise.
        """
        exact(self, GitRefs, "GitRefs.lane_range", "self")
        home = exact_path(home, "GitRefs.lane_range", "home")
        span = f"{self._base}..HEAD"
        try:
            trunk = self._trunk_commit(home)
        except TrunkUndetermined as error:
            return LaneRange(self._lines("rev-list", "--reverse", span), str(error))
        return LaneRange(
            self._lines("rev-list", "--reverse", span, "--not", trunk), None
        )

    @refused_by_value
    def lane_commits(self, home: Path) -> list[str]:
        """Full hashes of the lane's commits, oldest first (see lane_range)."""
        exact(self, GitRefs, "GitRefs.lane_commits", "self")
        home = exact_path(home, "GitRefs.lane_commits", "home")
        return list(self.lane_range(home).commits)

    @refused_by_value
    def trunk_commit(self, home: Path) -> str:
        """The commit at the tip of the trunk that lanes.trunk names, read from the main checkout's configuration, then
        from the global one.

        The trunk is a branch, refs/heads/<name>, as the trunk guard reads it. A name that is not a branch (HEAD, a tag,
        a commit, a misspelt name) and the branch the lane is on are not trunks. Each raises TrunkUndetermined with the
        reason. A configuration file that cannot be read is refused by its reader; the configured reader turns that
        refusal into TrunkUndetermined so that the packet can state the rule it used.
        """
        exact(self, GitRefs, "GitRefs.trunk_commit", "self")
        home = exact_path(home, "GitRefs.trunk_commit", "home")
        return self._trunk_commit(home)

    @refused_by_value
    def resolve(self, revision: str) -> str | None:
        """The full hash of a commit, or None when the revision names no commit."""
        exact(self, GitRefs, "GitRefs.resolve", "self")
        revision = exact_text(revision, "GitRefs.resolve", "revision")
        if revision.startswith("-"):
            return None
        completed = self._run(
            "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}"
        )
        if completed.returncode != 0:
            return None
        return completed.stdout.decode("utf-8").strip()

    @refused_by_value
    def subject(self, commit: str) -> str:
        exact(self, GitRefs, "GitRefs.subject", "self")
        commit = exact_text(commit, "GitRefs.subject", "commit")
        return self._text("log", "-1", "--format=%s", commit).strip()

    @refused_by_value
    def short(self, commit: str) -> str:
        """The abbreviated hash git prints for a commit, the one an interactive rebase lists it by."""
        exact(self, GitRefs, "GitRefs.short", "self")
        commit = exact_text(commit, "GitRefs.short", "commit")
        return self._text("rev-parse", "--short", commit).strip()

    @refused_by_value
    def parent(self, commit: str) -> str | None:
        """The first parent, or None for a root commit."""
        exact(self, GitRefs, "GitRefs.parent", "self")
        commit = exact_text(commit, "GitRefs.parent", "commit")
        return self.resolve(f"{commit}^")

    @refused_by_value
    def files(self, commit: str) -> list[str]:
        exact(self, GitRefs, "GitRefs.files", "self")
        commit = exact_text(commit, "GitRefs.files", "commit")
        return self._lines(
            "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", commit
        )

    @refused_by_value
    def export(self, commit: str, target: Path) -> Path:
        """The tree of the commit, unpacked into target (replaced when it exists)."""
        exact(self, GitRefs, "GitRefs.export", "self")
        commit = exact_text(commit, "GitRefs.export", "commit")
        target = exact_path(target, "GitRefs.export", "target")
        archive = self._run("archive", "--format=tar", commit)
        if archive.returncode != 0:
            detail = archive.stderr.decode("utf-8", errors="replace").strip()
            raise GitDiffError(f"git archive of {commit} failed: {detail}")
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tree:
            tree.extractall(target, filter="data")
        return target

    def _trunk_commit(self, home: Path) -> str:
        main = self._main_checkout()
        name = self._configured(main, home)
        if name is None:
            from nwcore.domain.location.common_locations import COMMON_LOCATIONS

            config = Path(*COMMON_LOCATIONS.segments("configuration.file"))
            raise TrunkUndetermined(
                f"no lanes.trunk is set in {main / config} or {home / config}: "
                "set lanes.trunk to the branch the lane was cut from"
            )
        return self._branch_commit(name)

    def _branch_commit(self, name: str) -> str:
        """The tip of the branch that a trunk name names; TrunkUndetermined when the name cannot be a trunk."""
        ref = f"refs/heads/{name}"
        shown = self._run("show-ref", "--verify", "--hash", ref)
        commit = shown.stdout.decode("utf-8", errors="replace").strip()
        if shown.returncode != 0 or not commit:
            raise TrunkUndetermined(
                f"lanes.trunk names {name}, which is not a branch of the repository ({ref} does not exist): "
                "a tag, a commit or HEAD cannot be the trunk; set lanes.trunk to the branch the lane was cut from"
            )
        current = self._run("symbolic-ref", "--quiet", "HEAD")
        if current.returncode == 0 and current.stdout.decode("utf-8").strip() == ref:
            raise TrunkUndetermined(
                f"lanes.trunk names {name}, the branch this lane is on: a lane cannot be its own trunk; "
                "set lanes.trunk to the branch the lane was cut from"
            )
        return commit

    def _main_checkout(self) -> Path:
        """The primary checkout: the parent of the common git directory that the primary and linked worktrees share.

        Raises TrunkUndetermined when git cannot say where it is, so that the packet can state the rule it used.
        """
        if self._primary is not None:
            return self._primary
        try:
            common = self._text(
                "rev-parse", "--path-format=absolute", "--git-common-dir"
            ).strip()
        except GitDiffError as error:
            raise TrunkUndetermined(f"git cannot read the trunk: {error}") from None
        return Path(common).parent

    def _lines(self, *args: str) -> list[str]:
        return nonblank_lines(self._text(*args))

    def _text(self, *args: str) -> str:
        completed = self._run(*args)
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise GitDiffError(
                f"git {args[0]} failed: {detail or 'exit ' + str(completed.returncode)}"
            )
        return completed.stdout.decode("utf-8", errors="replace")

    def _run(self, *args: str) -> GitCompleted:
        completed = read_git(self._top, args)
        if isinstance(completed, ArgumentRefused):
            raise GitDiffError(completed.message)
        return completed

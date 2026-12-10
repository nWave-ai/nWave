"""Facts of the change from BASE, read with git.

Two modes. Working-tree mode (before craft) covers uncommitted and untracked files, so a test written before the code
exists is evidence. Committed mode (after craft) reads BASE to HEAD only. The parsing is pure (nwcore.domain.lane.diff_facts);
this class only runs git and reads the files.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.adapters.lane.git_fact import read_git
from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.diff_facts import (
    added_lines_of,
    line_counts_of,
    name_status_of,
    nonblank_lines,
)
from nwcore.domain.lane.git_diff_error import GitDiffError


class GitDiff:
    def __init__(
        self, top: str, base: str, working: bool, excluded: frozenset[str] = frozenset()
    ) -> None:
        self._top = top
        self._base = base
        self._working = working
        self._excluded = excluded
        self._added: dict[str, frozenset[int]] | None = None
        self._untracked: frozenset[str] | None = None

    @refused_by_value
    def names(self) -> frozenset[str]:
        exact(self, GitDiff, "GitDiff.names", "self")
        if not self._working:
            output = self._git(
                "diff", "--name-only", "--no-renames", self._base, "HEAD"
            )
            return frozenset(nonblank_lines(output)) - self._excluded
        return (
            frozenset(self._tracked_names() | self._untracked_names()) - self._excluded
        )

    @refused_by_value
    def name_status(self) -> list[tuple[str, str]]:
        """Committed mode: each changed path with its status letter (A, M or D), in path order."""
        exact(self, GitDiff, "GitDiff.name_status", "self")
        output = self._git("diff", "--name-status", "--no-renames", self._base, "HEAD")
        return [
            entry for entry in name_status_of(output) if entry[1] not in self._excluded
        ]

    @refused_by_value
    def line_counts(self) -> dict[str, tuple[int | None, int | None]]:
        """Committed mode: added and deleted lines per path; None for a binary file, which git does not count."""
        exact(self, GitDiff, "GitDiff.line_counts", "self")
        output = self._git("diff", "--numstat", "--no-renames", self._base, "HEAD")
        return {
            path: counts
            for path, counts in line_counts_of(output).items()
            if path not in self._excluded
        }

    @refused_by_value
    def added_lines(self, path: str) -> frozenset[int]:
        exact(self, GitDiff, "GitDiff.added_lines", "self")
        path = exact_text(path, "GitDiff.added_lines", "path")
        if self._added is None:
            self._added = added_lines_of(self._diff_text())
        if path in self._untracked_names():
            text = self.text(path)
            return (
                frozenset(range(1, len(text.splitlines()) + 1)) if text else frozenset()
            )
        return self._added.get(path, frozenset())

    @refused_by_value
    def text(self, path: str) -> str | None:
        exact(self, GitDiff, "GitDiff.text", "self")
        path = exact_text(path, "GitDiff.text", "path")
        if self._working:
            file = Path(self._top) / path
            if not file.is_file():
                return None
            try:
                return file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                return None
        try:
            return self._git("show", f"HEAD:{path}")
        except GitDiffError:
            return None

    def _diff_text(self) -> str:
        pinned = [
            "diff",
            "-U0",
            "--no-renames",
            "--no-ext-diff",
            "--src-prefix=a/",
            "--dst-prefix=b/",
        ]
        if self._working:
            return self._git(*pinned, self._base)
        return self._git(*pinned, self._base, "HEAD")

    def _tracked_names(self) -> set[str]:
        output = self._git("diff", "--name-only", "--no-renames", self._base)
        return set(nonblank_lines(output))

    def _untracked_names(self) -> frozenset[str]:
        if self._untracked is None:
            output = self._git("ls-files", "--others", "--exclude-standard")
            self._untracked = frozenset(nonblank_lines(output))
        return self._untracked

    def _git(self, *args: str) -> str:
        completed = read_git(self._top, args)
        if isinstance(completed, ArgumentRefused):
            raise GitDiffError(completed.message)
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise GitDiffError(f"git {args[0]} failed: {detail}")
        return completed.stdout.decode("utf-8", errors="replace")

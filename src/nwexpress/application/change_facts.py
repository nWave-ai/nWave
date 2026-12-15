"""The observed side effects and the commits of the change, read with git from BASE to HEAD and never typed by the executor.

The commits are the lane's own: those the trunk does not hold. When git cannot read a section, that section says so; it
never shows an empty list as a fact, and a section that reads fine is shown even when another one cannot be read.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane.lane_range import GitRefs
from nwcore.domain.lane.git_diff_error import GitDiffError
from nwexpress.domain.baseline import Baseline
from nwexpress.infrastructure.baseline_store import change_of
from nwexpress.infrastructure.configured_trunk import configured_trunk_or_undetermined


if TYPE_CHECKING:
    from nwexpress.infrastructure.candidate_reader import CheckoutAnswers


class ChangeFacts:
    SIDE_EFFECTS = "## Observed side effects (git, BASE to HEAD)"
    COMMITS = "## Commits (git log, BASE to HEAD)"

    def __init__(
        self, baseline: Baseline, reads: CheckoutAnswers | None = None
    ) -> None:
        self._baseline = baseline
        self._reads = reads

    def lines(self) -> list[str]:
        if not self._baseline.is_available or self._baseline.top is None:
            return self._unverified(self._baseline.reason or "no baseline")
        return [*self._side_effects(), "", *self._commits()]

    def _side_effects(self) -> list[str]:
        try:
            diff = change_of(self._baseline, working=False)
            entries = diff.name_status()
            counts = diff.line_counts()
        except GitDiffError as error:
            return [self.SIDE_EFFECTS, "", f"- not verified: {error}"]
        lines = [self.SIDE_EFFECTS, ""]
        if not entries:
            lines.append("- none: the change touches no file from BASE to HEAD")
        for status, path in entries:
            added, deleted = counts.get(path, (None, None))
            lines.append(f"- {status} {path} ({self._amount(added, deleted)})")
        return lines

    def _commits(self) -> list[str]:
        primary = (
            None
            if self._reads is None
            else self._reads.primary_checkout(Path(self._baseline.top))
        )
        git = GitRefs(
            str(self._baseline.top),
            str(self._baseline.sha),
            configured=configured_trunk_or_undetermined,
            primary=primary,
        )
        try:
            described = [
                f"- {git.short(full)} {git.subject(full)}"
                for full in git.lane_commits(Path.home())
            ]
        except GitDiffError as error:
            return [self.COMMITS, "", f"- not verified: {error}", ""]
        return [self.COMMITS, "", *(described or ["- none"]), ""]

    def _unverified(self, reason: str) -> list[str]:
        return [
            self.SIDE_EFFECTS,
            "",
            f"- not verified: {reason}",
            "",
            self.COMMITS,
            "",
            f"- not verified: {reason}",
            "",
        ]

    @staticmethod
    def _amount(added: int | None, deleted: int | None) -> str:
        if added is None or deleted is None:
            return "binary"
        return f"+{added} -{deleted} lines"

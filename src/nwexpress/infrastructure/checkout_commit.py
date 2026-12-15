"""The commit the nwexpress checkout is at, or None when that checkout is not a git repository or git cannot run."""

from __future__ import annotations

from nwcore.adapters.lane.lane_range import GitRefs
from nwcore.domain.lane.git_diff_error import GitDiffError
from nwexpress.infrastructure.configured_trunk import configured_trunk_or_undetermined
from nwexpress.infrastructure.package_paths import PackagePaths


class CheckoutCommit:
    @staticmethod
    def read() -> str | None:
        # A venv inside a user's repository would otherwise resolve that repository's commit by
        # walking up from the package; the nwexpress checkout must own its own .git.
        if not (PackagePaths.REPOSITORY / ".git").exists():
            return None
        try:
            return GitRefs(
                str(PackagePaths.REPOSITORY),
                "HEAD",
                configured=configured_trunk_or_undetermined,
            ).resolve("HEAD")
        except GitDiffError:
            return None

"""The packet's reading of the commits that carry a release type and change only documents.

A thin shell: it reads the lane's commits with git (those from the recorded base to HEAD, minus the trunk's commits when
the trunk is known), decides with domain/release_commit, and returns the refusal the packet raises. Nothing is written
here; the packet raises the refusal before it writes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.adapters.lane.lane_range import GitRefs
from nwexpress.domain import release_commit
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.configured_trunk import configured_trunk_or_undetermined


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.domain.release_commit import Commit
    from nwexpress.infrastructure.candidate_reader import CheckoutAnswers


WHY = (
    "a repository that derives its version from conventional commits turns feat into a minor release and fix, perf "
    "and refactor into patch releases (CLAUDE.md, Before you commit); a commit that changes only documents or evidence "
    f"is {release_commit.DOCUMENT_TYPE} or chore, so it must not carry a release type"
)


@dataclass(frozen=True)
class LaneCommits:
    """The lane's commits, oldest first, and the reason the trunk is unknown (None when the trunk excludes its commits)."""

    commits: tuple[Commit, ...]
    unknown_trunk: str | None


def read_commits(
    root: Path, base: str, home: Path, reads: CheckoutAnswers | None = None
) -> LaneCommits:
    """The lane's commits, each with its short hash, subject and changed paths, and the rule that chose them.

    Raises GitDiffError when git cannot answer; nothing is returned as an empty list in that case.
    """
    primary = None if reads is None else reads.primary_checkout(root)
    git = GitRefs(
        str(root), base, configured=configured_trunk_or_undetermined, primary=primary
    )
    lane = git.lane_range(home)
    return LaneCommits(
        commits=tuple(
            release_commit.Commit(
                git.short(full), git.subject(full), tuple(git.files(full))
            )
            for full in lane.commits
        ),
        unknown_trunk=lane.unknown_trunk,
    )


def refusal(commits: tuple[Commit, ...], root: Path) -> Refusal | None:
    """The refusal that names every commit carrying a release type over documents only; None when there is none."""
    refused = tuple(commit for commit in commits if release_commit.refusable(commit))
    if not refused:
        return None
    listing = "; ".join(
        f"{commit.short} '{commit.subject}' (use {release_commit.DOCUMENT_TYPE})"
        for commit in refused
    )
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=f"{len(refused)} commit(s) carry a release type but change only documents: {listing}",
        why=WHY,
        how=release_commit.rewrite_text(str(root), refused),
    )

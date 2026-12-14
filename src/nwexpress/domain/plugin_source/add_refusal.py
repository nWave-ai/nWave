"""The two refusals the add decision makes: a digest that names other bytes than the ones fetched, and a changed archive.

Both say WHAT differed with every digest they hold, WHY the add refuses, and HOW a person approves, with the command printed in
full by approving_command, so the person who reads the refusal runs it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_source.approving_command import approving_command


if TYPE_CHECKING:
    from nwexpress.domain.plugin_source.approval_request import ApprovalRequest
    from nwexpress.domain.plugin_source.lock_entry import LockEntry


def _tree_clause(recorded: LockEntry, fetched: LockEntry) -> str:
    if recorded.tree_digest == fetched.tree_digest:
        return (
            f"the files of the plugin are the same, with tree digest {fetched.tree_digest.value}: only the archive differs, "
            "for example a recompressed zip"
        )
    return (
        f"the files of the plugin differ too: they digest to {fetched.tree_digest.value}, and the lock records "
        f"{recorded.tree_digest.value}"
    )


def digest_mismatch_defect(
    fetched: LockEntry, requested: ApprovalRequest
) -> ManifestDefect:
    return ManifestDefect(
        what=(
            f"the digest {requested.digest.value} you approve is not the archive digest {fetched.archive_digest.value} of the "
            f"archive fetched for {fetched.repository.reference} at {fetched.commit.value}"
        ),
        why="an approval covers exactly the bytes that were fetched, so a digest of other bytes approves nothing and nothing was written",
        how=(
            "compare the fetched digest with the one the author published, then run "
            f"{approving_command(fetched.repository, fetched.commit, fetched.archive_digest)}"
        ),
    )


def changed_archive_defect(recorded: LockEntry, fetched: LockEntry) -> ManifestDefect:
    return ManifestDefect(
        what=(
            f"the archive fetched for {fetched.repository.reference} at {fetched.commit.value} has the archive digest "
            f"{fetched.archive_digest.value}, and the lock records {recorded.archive_digest.value} for that commit; "
            f"{_tree_clause(recorded, fetched)}"
        ),
        why="a project runs only the bytes a named person approved, so the archive of a commit that changed is refused until a person approves its new digest; the installed copy and the lock stay as they are",
        how=(
            "if you trust the new archive, compare its digest with the one the author published, then run "
            f"{approving_command(fetched.repository, fetched.commit, fetched.archive_digest)}"
        ),
    )

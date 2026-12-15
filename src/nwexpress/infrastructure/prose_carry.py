"""The adapter of the ProseCarryPort: reads the commits in git and the prose roots the project declares, and asks nwcore's
pure decision whether the change from the accepted candidate to the observed one is prose only.

The briefs are the owner decision of 4 Dec 2026 (a brief written after an accepted review reports it, it is not what was
reviewed); their patterns are derived from the location table, never typed twice. git is optional: any failure to answer is
a reason in NotProseOnly, so the review gate keeps its refusal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.git.git_run import GitNotRun
from nwcore.git.invoke import invoke
from nwcore.review.file_reason import FileReason
from nwcore.review.form_fix_decision import form_fix_only
from nwcore.review.not_form_fix_only import NotFormFixOnly
from nwcore.review.not_prose_only import NotProseOnly
from nwcore.review.path_pattern import covers
from nwcore.review.prose_decision import prose_only
from nwcore.review.prose_rules import ProseRules
from nwexpress.configuration.locations import LOCATIONS
from nwexpress.infrastructure.changes_between_commits import (
    HISTORY,
    TIMEOUT_S,
    read_changes,
)
from nwexpress.infrastructure.declared_tiers import prose_roots_declared


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.review.form_fix_only import FormFixOnly
    from nwcore.review.form_fix_site import FormFixSite
    from nwcore.review.prose_only import ProseOnly

COMMIT_PREFIX = "commit:"
DOCS_FOLDER = "docs/feature/"
BRIEF_NAMES = ("brief.md", LOCATIONS.segments("feature.nwexpress.summary")[-1])
BRIEF_PATTERNS = tuple(f"{DOCS_FOLDER}**/{name}" for name in BRIEF_NAMES)


class ProseCarry:
    """The decision for one pair of candidates; it keeps no state."""

    def carry(
        self, root: Path, home: Path, accepted: str, observed: str
    ) -> ProseOnly | NotProseOnly:
        history = _history_reason(root, accepted, observed)
        if history is not None:
            return NotProseOnly((history,))
        changes = read_changes(
            root,
            accepted.removeprefix(COMMIT_PREFIX),
            observed.removeprefix(COMMIT_PREFIX),
        )
        if isinstance(changes, FileReason):
            return NotProseOnly((changes,))
        decided = prose_only(
            changes.files, ProseRules(prose_roots_declared(root, home), BRIEF_PATTERNS)
        )
        if isinstance(decided, NotProseOnly):
            return NotProseOnly((*changes.unread, *decided.reasons))
        return NotProseOnly(changes.unread) if changes.unread else decided

    def form_fix(
        self, root: Path, accepted: str, observed: str, sites: tuple[FormFixSite, ...]
    ) -> FormFixOnly | NotFormFixOnly:
        """Whether the change from the accepted candidate to the observed one fixes the cited form findings and nothing else.
        A brief written after an accepted review is not part of the fix (owner decision of 4 Dec 2026), so it is set aside."""
        history = _history_reason(root, accepted, observed)
        if history is not None:
            return NotFormFixOnly((history,))
        changes = read_changes(
            root,
            accepted.removeprefix(COMMIT_PREFIX),
            observed.removeprefix(COMMIT_PREFIX),
        )
        if isinstance(changes, FileReason):
            return NotFormFixOnly((changes,))
        files = tuple(
            change
            for change in changes.files
            if not any(covers(pattern, change.path) for pattern in BRIEF_PATTERNS)
        )
        decided = form_fix_only(files, sites)
        if isinstance(decided, NotFormFixOnly):
            return NotFormFixOnly((*changes.unread, *decided.reasons))
        return NotFormFixOnly(changes.unread) if changes.unread else decided


def _history_reason(root: Path, accepted: str, observed: str) -> FileReason | None:
    """None when the accepted candidate is a commit that is an ancestor of the observed commit; otherwise why not."""
    if not (accepted.startswith(COMMIT_PREFIX) and observed.startswith(COMMIT_PREFIX)):
        return FileReason(
            HISTORY,
            f"candidate {accepted} or {observed} is not a commit (a digest names an uncommitted tree), so there is no history to compare",
        )
    completed = invoke(
        root,
        (
            "merge-base",
            "--is-ancestor",
            accepted.removeprefix(COMMIT_PREFIX),
            observed.removeprefix(COMMIT_PREFIX),
        ),
        environment=None,
        timeout=TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(completed, GitNotRun) or completed.code not in (0, 1):
        return FileReason(
            HISTORY,
            "git could not tell whether the accepted candidate is an ancestor of the observed one",
        )
    if completed.code == 1:
        return FileReason(
            HISTORY,
            f"the accepted candidate {accepted} is not an ancestor of {observed}: a review is carried only over later commits of the same history",
        )
    return None

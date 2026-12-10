"""The blockers of one delivery, decided in one pass from its facts and its rebuildable rules.

One rule for every tool that removes a lane: a tracked change always blocks; an untracked or ignored path blocks unless the
rebuildable rules admit it; a branch checked out elsewhere, a commit the target lacks, or a merge the target lacks blocks.
"""

from __future__ import annotations

from nwcore.domain.arguments.checks import exact, exact_texts, refused_by_value
from nwcore.domain.lane.blocker import Blocker
from nwcore.domain.lane.blocker_kind import BlockerKind
from nwcore.domain.lane.reclaim_facts import ReclaimFacts
from nwcore.domain.lane.reclaim_rules import RebuildableRules


@refused_by_value
def blockers_of(facts: ReclaimFacts, rules: RebuildableRules) -> tuple[Blocker, ...]:
    """Every blocker of the delivery, in the order: other worktrees holding the branch, dirty paths, ignored paths no
    rule admits, unintegrated commits, merges."""
    checked = exact(facts, ReclaimFacts, "blockers_of", "facts")
    checked_out = exact_texts(checked.checked_out_in, tuple, "blockers_of", "facts")
    dirty = exact_texts(checked.dirty, tuple, "blockers_of", "facts")
    untracked = frozenset(exact_texts(checked.untracked, tuple, "blockers_of", "facts"))
    ignored = exact_texts(checked.ignored, tuple, "blockers_of", "facts")
    unintegrated = exact_texts(checked.unintegrated, tuple, "blockers_of", "facts")
    merges = exact_texts(checked.merges, tuple, "blockers_of", "facts")
    admitted = exact(rules, RebuildableRules, "blockers_of", "rules")
    return (
        *(Blocker(BlockerKind.CHECKED_OUT, path) for path in checked_out),
        *(
            Blocker(BlockerKind.DIRTY, path)
            for path in dirty
            if not (path in untracked and admitted.admits(path))
        ),
        *(
            Blocker(BlockerKind.IGNORED, path)
            for path in ignored
            if not admitted.admits(path)
        ),
        *(Blocker(BlockerKind.UNINTEGRATED, commit) for commit in unintegrated),
        *(Blocker(BlockerKind.MERGE, commit) for commit in merges),
    )

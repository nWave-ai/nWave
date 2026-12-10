"""The refusals of removing a finished lane: a tip the candidate lacks, uncommitted or undeclared files, and a branch held by
another worktree. The result names the classified paths, whether the lane was a worktree, and its branch when it had one.
"""

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.blocker_kind import BlockerKind
from nwcore.domain.lane.blockers import blockers_of
from nwcore.domain.lane.cleanup_facts import CleanupFacts
from nwcore.domain.lane.problem import problem
from nwcore.domain.lane.produced import produced
from nwcore.domain.lane.reclaim_facts import ReclaimFacts
from nwcore.domain.lane.reclaim_rules import RebuildableRules
from nwcore.domain.lane.tracked_changes import tracked_changes
from nwcore.result.checks import checked


UNDECLARED_HOW = (
    "If this file is user work, move it outside the lane and rerun the same lane "
    "integrate. If it belongs to the project, commit it in the lane, run {TOOL} lane "
    "compose again and integrate with the two values it prints. Only if it is "
    "intentionally safe to delete, merge "
    '{"lanes": {"disposable": ["PATTERN"]}} into ROOT/.nwave/config.json in the '
    "main worktree passed as --repo-root, preserving all other settings, lanes.trunk "
    "and existing patterns, commit that change on trunk, run {TOOL} lane compose "
    "again and integrate with the two values it prints. PATTERN is a deliberate "
    "lane-worktree-relative POSIX path pattern, not prefixed with lanes/FEATURE; "
    "one list entry per pattern. lane integrate deletes matching paths and removes "
    "the lane; the built-in rebuildable rules and the declared patterns are the only "
    "patterns that remove a path. Never "
    "declare user work disposable merely to finish."
)


@refused_by_value
def finalization(facts: CleanupFacts, tool: str):
    cleanup = exact(facts, CleanupFacts, "finalization", "facts")
    label = exact_text(tool, "finalization", "tool")
    lane = exact(cleanup.lane, dict, "finalization", "lane")
    observed = exact(cleanup.observed, dict, "finalization", "observed")
    worktree = lane.get("path") == "worktree"
    branch = lane.get("branch") is not None
    merged = (
        (
            problem(
                "LaneNotMerged",
                "",
                "The lane tip is not contained in CANDIDATE.",
                "Run "
                + label
                + " lane compose again and integrate with the two values it prints.",
            ),
        )
        if branch
        and cleanup.candidate_known
        and produced(observed, "candidate")
        and bool(observed["candidate"])
        and produced(observed, "lane_in_candidate")
        and not observed["lane_in_candidate"]
        else ()
    )
    status = (
        tuple(observed["status"]) if worktree and produced(observed, "status") else ()
    )
    rules = _lane_rules(observed, cleanup.patterns, cleanup.patterns_known)
    removal = observed.get("removal")
    reclaim = (
        removal
        if isinstance(removal, ReclaimFacts)
        else ReclaimFacts(
            dirty=tuple(path for code, path in status if code != "!!"),
            ignored=tuple(path for code, path in status if code == "!!"),
            unintegrated=(),
            merges=(),
            checked_out_in=(),
            untracked=tuple(path for code, path in status if code == "??"),
        )
    )
    # Unintegrated commits and merges are not reported here: the lane tip must already be contained in CANDIDATE
    # (LaneNotMerged), and a contained tip has no commit the candidate lacks by patch, so that check cannot add a refusal.
    blockers = blockers_of(reclaim, rules) if rules is not None else ()
    undeclared_paths = tuple(
        blocker.subject
        for blocker in blockers
        if blocker.kind is BlockerKind.IGNORED
        or (blocker.kind is BlockerKind.DIRTY and blocker.subject in reclaim.untracked)
    )
    classified = (
        tuple(
            path
            for code, path in status
            if code in ("??", "!!") and path not in undeclared_paths
        )
        if rules is not None
        else ()
    )
    undeclared = tuple(
        problem(
            "LaneFileUndeclared",
            path,
            "No built-in or project disposable pattern covers this file.",
            UNDECLARED_HOW.replace("{TOOL}", label),
        )
        for path in undeclared_paths
    )
    checked_out = tuple(
        problem(
            "LaneCheckedOut",
            blocker.subject,
            "The lane branch is checked out in another worktree.",
            "Remove that worktree with git worktree remove after checking it holds nothing to keep, then run this command again.",
        )
        for blocker in blockers
        if blocker.kind is BlockerKind.CHECKED_OUT
    )
    return checked(
        (classified, worktree, branch),
        (
            *merged,
            *tracked_changes(status, "LaneUncommitted"),
            *undeclared,
            *checked_out,
        ),
    )


def _lane_rules(
    observed: dict, patterns: tuple, known: bool
) -> RebuildableRules | None:
    """The rebuildable rules a lane is judged by: the built-in data file and the declared patterns. None when either the
    built-in rules or the declared patterns cannot be read."""
    builtin = observed.get("rebuildable")
    if not isinstance(builtin, RebuildableRules) or not known:
        return None
    return builtin.with_patterns(patterns)

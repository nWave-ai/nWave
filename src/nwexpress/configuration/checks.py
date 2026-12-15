"""The checks of the nwexpress keys it owns. The common keys are checked by nwcore's key table, with nwdes' checks.

A declared key takes the value the file holds. The request domains and the command bound are not yet checked here: they
are read as the value the file holds, and their consumers check them (ADR-CORE-003 D1.2 names them as open). The state
strategy is the one closed word: a value outside its two strategies is refused here, where the file is read. The prose
roots are a list of path patterns, shape-checked here for the same reason: an entry that could not be matched would silently
change what the review gate carries over.
"""

import re

from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal as CoreRefusal


DOCUMENT = "document"
JOURNAL = "journal"
STATE_STRATEGIES = (DOCUMENT, JOURNAL)


def accept_any(value: object):
    return Built(value)


def state_strategy(value: object):
    if isinstance(value, str) and value in STATE_STRATEGIES:
        return Built(value)
    return Refused(
        CoreRefusal(
            Defect(
                what=f"the state strategy {value!r} is not one of {', '.join(STATE_STRATEGIES)}",
                why="the state strategy selects where a run keeps its state: document (one JSON file per fact) or journal (records of a journal file of the fact)",
                how="Set state.strategy to document, or remove the key to keep the default document strategy.",
            )
        )
    )


PLUGIN_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def plugin_names(value: object):
    """The plugins a project keeps in effect: None (no key, every plugin of the lock), or a list of distinct plugin names, each a
    lowercase word or words joined by hyphens. Any other shape is refused."""
    if value is None:
        return Built(None)
    if (
        isinstance(value, list)
        and all(isinstance(name, str) and PLUGIN_NAME.fullmatch(name) for name in value)
        and len(set(value)) == len(value)
    ):
        return Built(tuple(value))
    return Refused(
        CoreRefusal(
            Defect(
                what=f"plugins {value!r} is not a list of distinct plugin names",
                why="the plugins in effect are read from this key; a value that names no plugin would switch nothing",
                how='Write the key as a JSON list of plugin names, each named once, e.g. ["refactor-flow"].',
            )
        )
    )


def prose_roots(value: object):
    """The prose roots a project declares: a list of repository-relative path patterns, each a folder (ending in a slash) or
    a file pattern, never absolute, never leaving the repository, never empty. A value of another shape is refused."""
    wrong = _prose_roots_defect(value)
    if wrong is None and isinstance(value, list):
        return Built(tuple(value))
    return Refused(
        CoreRefusal(
            Defect(
                what=f"prose.roots {value!r} is not a list of repository-relative path patterns: {wrong}",
                why="a markdown or text file counts as prose, so that a review is carried over a change to it, only under a declared root; an unusable root would silently widen or empty the set of changes the review gate trusts",
                how='Set prose.roots to a list such as ["docs/analysis/", "docs/feature/*/nwexpress/summary.md"]; a folder ends in a slash, a pattern may use * and ** and never starts with a slash or holds "..". Remove the key to declare no prose root.',
            )
        )
    )


def _prose_roots_defect(value: object) -> str | None:
    if not isinstance(value, list):
        return "it must be a JSON list"
    for entry in value:
        if not isinstance(entry, str) or not entry:
            return f"entry {entry!r} must be a non-empty string"
        if entry.startswith("/") or "\\" in entry or ".." in entry.split("/"):
            return f"entry {entry!r} must be relative, use forward slashes and stay inside the repository"
        if "" in entry.rstrip("/").split("/"):
            return f"entry {entry!r} holds an empty folder name"
    return None

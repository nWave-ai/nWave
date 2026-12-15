"""Which RAM temporary folders a run may remove: those whose owning process is no longer alive.

Pure. The shell lists the marked folders and asks the operating system which process ids are alive; this decision names the
folders whose owner is not among them. A folder whose owner is alive is never named, so a concurrent run keeps its folder.
"""

from __future__ import annotations


def stale_folders(facts: tuple, alive: frozenset[int]) -> tuple[str, ...]:
    """The names of the folders whose owning process id is not alive, in the order given."""
    return tuple(fact.name for fact in facts if fact.owner_pid not in alive)

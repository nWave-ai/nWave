"""Whether a process of one user can reach a folder by its path: every folder from it up to the root must let that user through.

A path entry is one folder of the path, as its owner's user id and its mode. A path entry lets a process through when it grants
execute to the group or to others, or when it grants execute to its owner and the process is that owner. The rule is
conservative: a group or other execute bit may name a group the process is not in, and an access list shows its mask in the
group bits, so either way the entry counts as passable. A path entry that grants no execute to group or others, and not to its
owner's process, certainly denies the process.

The limit of this model: a process of uid 0 can pass any mode. Root's unreadable working directories are counted by the caller
regardless of the modes, so the model never applies to root. A process that entered a folder before a later change of its modes
is outside what the modes can show.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.arguments.checks import exact, refused_by_value
from nwcore.domain.lane.process_user import ProcessUser


GROUP_OR_OTHER_EXECUTE = 0o011
OWNER_EXECUTE = 0o100


@dataclass(frozen=True)
class PathEntry:
    owner: int
    mode: int


def _let_through(entry: PathEntry, user: ProcessUser) -> bool:
    if entry.mode & GROUP_OR_OTHER_EXECUTE:
        return True
    return entry.owner == user.uid and bool(entry.mode & OWNER_EXECUTE)


@refused_by_value
def could_reach(entries: tuple[PathEntry, ...], user: ProcessUser) -> bool:
    """True unless some entry of the path certainly denies a process of user. The entries are the folder and every folder above it."""
    path = exact(entries, tuple, "could_reach", "entries")
    process = exact(user, ProcessUser, "could_reach", "user")
    return all(
        _let_through(exact(entry, PathEntry, "could_reach", "entries"), process)
        for entry in path
    )

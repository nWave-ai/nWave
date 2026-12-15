"""The state of one lane temporary folder as the stale listing decides it: a closed choice of five outcomes.

STALE belongs to no live lane, nothing readable holds it, and no unreadable working directory could hold it, so the remove
option may delete it. STALE_UNPROVEN has the same readable facts, but some working directories that could hold it could not
be read; the listing says how many, and the remove option deletes it only on an explicit flag. LIVE is the folder of a lane
with a registered worktree. IN_USE is a folder a readable process has as its working directory. UNDECIDED is a folder whose
worktrees cannot be known from the checkout the listing runs in.
"""

from __future__ import annotations

from enum import Enum


class FolderState(Enum):
    STALE = "stale"
    STALE_UNPROVEN = "stale unproven"
    LIVE = "live"
    IN_USE = "in use"
    UNDECIDED = "undecided"

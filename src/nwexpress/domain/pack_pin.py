"""The pin of a plugin run's pack copy: the digest the kit record names must equal the digest of the copy now.

A run prints review rows and runs its verbs from its own copy of the plugin folder. Any changed byte of that copy changes the
digest, and the run refuses before any verb acts or writes, naming both digests.
"""

from __future__ import annotations

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


def pin_refusal(recorded: str, current: str) -> Refusal | None:
    """None when the copy still holds the recorded digest; otherwise the refusal naming both digests."""
    if recorded == current:
        return None
    return Refusal(
        refusal_id=RefusalId.PART_INVALID,
        what=(
            f"the run's pack copy changed: the kit record names the digest {recorded}, "
            f"the copy now hashes to {current}"
        ),
        why="a run prints its review rows and runs its verbs from the copy it began with; a changed copy would make the run answer to rows it did not start with",
        how="restore the copy's bytes so that they hash to the recorded digest, or start a new run with init",
    )

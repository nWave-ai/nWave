"""What one lane open owns in its write phase, and the fingerprint that identifies each owned resource.

A resource enters the ledger only from the call that creates it, and the port records its fingerprint right after that call
returns success (resource_identity.capture). Undo removes or restores a resource only when resource_identity.still_ours says it
is still the one that was fingerprinted; otherwise it keeps the resource and names it.

The commit hooks take their snapshot in the step just before the installer, because the installer may fail after writing some
files. A hook file is recorded only when it was absent from that snapshot and now carries the generated marker, so a hook another
actor wrote is never recorded and never removed. When the installer moved a user's hook (decided by content, see lane_writes), the
generated hook is the runner of that user content: it is not recorded and it is kept (hooks_relocated).
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.lane_temporary_folder import LaneTemporaryFolder
    from nwcore.lane.open.lane_plan import LanePlan


class WriteLedger:
    """The resources one open owns, the fingerprint of each, the state each one replaced, and the step that runs now.

    KINDS names every kind of resource the ledger can hold. The generated foreign-owner and replaced-owner tests read it, so a
    kind without its cells turns them red.
    """

    KINDS = ("folder", "worktree", "branch", "hooks", "guard")

    def __init__(self, checkout: Path, plan: LanePlan) -> None:
        self.checkout = checkout
        self.dest = plan.folder
        self.branch = plan.branch
        self.commit = plan.base_commit
        self.step = ""
        self.folder: LaneTemporaryFolder | None = None
        self.folder_fingerprint: tuple[object, ...] | None = None
        self.worktree_owned = False
        self.worktree_fingerprint: tuple[object, ...] | None = None
        self.branch_owned = False
        self.branch_fingerprint: tuple[object, ...] | None = None
        self.hooks_snapshot: tuple[bytes | None, ...] | None = None
        self.legacy_before: tuple[bytes | None, ...] | None = None
        self.hooks_created: dict[str, tuple[Path, tuple[object, ...]]] = {}
        self.hooks_relocated: dict[str, tuple[Path, Path]] = {}
        self.guard_owned = False
        self.guard_path: Path | None = None
        self.guard_before: tuple[bytes, int] | None = None
        self.guard_fingerprint: tuple[object, ...] | None = None

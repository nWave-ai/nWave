"""Admits the folder a lane creates, as a pure decision over the volume facts: a RAM-backed or forbidden mount is refused; a
volume below the minimum free space is refused; a mount table nobody can read is a note, never a pass. The free space is
asked for through a callable, and only after the mount is admitted, so the decision reads a probe no earlier refusal needs.
Both the lane open and the other verbs of the tool decide the same way through this module."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.storage.policy import below_minimum_free
from nwcore.domain.storage.verdict import FileSystemVerdict
from nwcore.lane.open.lane_note import LaneNote
from nwcore.lane.open.lane_refused import LaneRefused
from nwcore.lane.open.note_kind import NoteKind
from nwcore.lane.open.records import exact_bool, exact_value
from nwcore.lane.open.refusal_kind import RefusalKind


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.storage.policy import StoragePolicy
    from nwcore.lane.open.storage_facts import StorageFacts


def storage_refusal(
    facts: StorageFacts, policy: StoragePolicy, read_free: Callable[[], int]
) -> LaneRefused | None:
    """The refusal of the folder's volume under the policy, or None when the volume is admitted. read_free is called
    once, and only when the mount is not refused: a forbidden mount is refused without any probe of free space."""
    if facts.verdict is FileSystemVerdict.RAM_BACKED and facts.mount is not None:
        return LaneRefused(
            RefusalKind.STORAGE_RAM_BACKED,
            (
                ("checkout", facts.checkout),
                ("target", facts.target),
                ("fstype", facts.mount.fstype),
                ("source", facts.mount.source),
            ),
        )
    free = exact_value(read_free(), int)
    if exact_bool(below_minimum_free(free, policy), "space answer"):
        return LaneRefused(
            RefusalKind.STORAGE_SPACE_LOW,
            (
                ("checkout", facts.checkout),
                ("target", facts.target),
                ("probe", facts.probe),
                ("free_bytes", free),
                ("min_free_gib", policy.min_free_gib),
            ),
        )
    return None


def storage_notes(facts: StorageFacts) -> tuple[LaneNote, ...]:
    """The note of a volume whose type could not be verified: the check did not run, and the note says so."""
    if facts.verdict is FileSystemVerdict.UNVERIFIED:
        return (LaneNote(NoteKind.FILESYSTEM_UNVERIFIED, (("target", facts.target),)),)
    return ()

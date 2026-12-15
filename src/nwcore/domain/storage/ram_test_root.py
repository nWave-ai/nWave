"""The admission of a folder on a RAM-backed file system: a pure decision over the volume facts, the marker and the free space.

Only the commands that admit a folder call it, and only for a folder whose volume is RAM-backed. The shell reads the
volume, the nearest marker and the free bytes and passes them here as values.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.storage.ram_admission import (
    Admitted,
    LaneRefused,
    NotRamBacked,
    RamAdmission,
    SpaceRefused,
    UnmarkedRefused,
)


if TYPE_CHECKING:
    from nwcore.domain.storage.ram_test_root_marker import RamTestRootMarker


MIB = 1 << 20


def decide_test_root_admission(
    *,
    ram_backed: bool,
    lane: bool,
    marker: RamTestRootMarker | None,
    free_bytes: int,
) -> RamAdmission:
    """The RAM outcome of one target: a lane is always refused, a test project needs a marker and enough free space."""
    if not ram_backed:
        return NotRamBacked()
    if lane:
        return LaneRefused()
    if marker is None:
        return UnmarkedRefused()
    free_mib = free_bytes // MIB
    if free_mib < marker.min_free_mib:
        return SpaceRefused(free_mib=free_mib, floor_mib=marker.min_free_mib)
    return Admitted(floor_mib=marker.min_free_mib)

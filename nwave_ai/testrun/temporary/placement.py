"""The placement of a test run's temporary folder on RAM, as a pure decision over the facts the shell reads.

A run is placed on the folder only when the folder exists, its mount is RAM-backed, the free space this user's quota leaves
on it, the memory available to the machine and the free space of the mount each meet the declared floor. Any other case
falls back to disk with the reason.
"""

from __future__ import annotations

from nwave_ai.testrun.temporary.placement_outcome import (
    FellBack,
    Placed,
    PlacementOutcome,
)


RAM_FILE_SYSTEMS = ("tmpfs", "ramfs")


def decide_placement(facts, floor_mib: int) -> PlacementOutcome:
    """Placed on the folder when it is present, RAM-backed, and the user's quota, the memory and the mount meet the floor; else FellBack with the reason.

    The user's quota is judged first: it is the limit this account cannot exceed on the shared mount, whatever the memory of the machine.
    """
    if not facts.present:
        return FellBack(reason=f"the folder {facts.folder} does not exist")
    if facts.fstype not in RAM_FILE_SYSTEMS:
        kind = facts.fstype or "a file system that could not be read"
        return FellBack(
            reason=f"{facts.folder} is on {kind}, not on a RAM-backed file system"
        )
    if facts.user_quota_free_mib is not None and facts.user_quota_free_mib < floor_mib:
        return FellBack(
            reason=(
                f"the RAM quota of this user leaves {facts.user_quota_free_mib} MiB on {facts.folder}, "
                f"below the floor of {floor_mib} MiB; the quota caps what this user may hold on the RAM mount, "
                "so free this user's files there or lower tests.temporary.min_free_mib"
            )
        )
    if facts.memory_available_mib < floor_mib:
        return FellBack(
            reason=f"memory available is {facts.memory_available_mib} MiB, below the floor of {floor_mib} MiB"
        )
    if facts.mount_free_mib < floor_mib:
        return FellBack(
            reason=f"the RAM mount {facts.folder} has {facts.mount_free_mib} MiB free, below the floor of {floor_mib} MiB"
        )
    return Placed(folder=facts.folder)

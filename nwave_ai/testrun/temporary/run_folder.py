"""Where a test run's temporary files go, and the TMPDIR the child gets from it.

Every outcome gives the child a folder the decision made, never the TMPDIR the caller inherits:
  - RAM ok: a new folder on the RAM mount, marked, with the notice that names it;
  - RAM unavailable: a new folder on the disk, under the account, with the WARNING that names it;
  - declared disk: a new folder on the disk, under the account, with the line that names it;
  - no TMPDIR in a delivery lane: no folder here; lane_run sets the lane folder and names it;
  - nested run: the TMPDIR is a folder a test run marked; the marker is the verification, and the decision keeps it.
The declaration decides between RAM and disk, and the declared disk outcome is checked before the marker.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwave_ai.testrun.free_space import TEMPORARY_VARIABLES
from nwave_ai.testrun.temporary.placement import decide_placement
from nwave_ai.testrun.temporary.placement_mode import Placement
from nwave_ai.testrun.temporary.placement_outcome import FellBack
from nwave_ai.testrun.temporary.ram_folder import (
    create_disk_run_folder,
    create_run_folder,
    read_marked_root,
    read_ram_facts,
    sweep_dead_folders,
)
from nwave_ai.testrun.temporary.run_placement import RunPlacement
from nwcore.domain.storage.ram_test_root import decide_test_root_admission


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwave_ai.testrun.temporary.temporary_declaration import TemporaryDeclaration
    from nwcore.domain.storage.ram_admission import RamAdmission


def place_run_folder(
    declared: TemporaryDeclaration,
    environment: Mapping[str, str],
    *,
    lane: bool,
    disk_base: str,
) -> RunPlacement:
    """The placement of one run: a RAM folder or a disk folder this decision made, or, for a lane with no TMPDIR, none
    (lane_run sets the lane folder), and the one line that says which folder the child uses."""
    if declared.placement is Placement.DISK:
        return _on_disk(
            environment,
            lane=lane,
            disk_base=disk_base,
            why="the declared placement is disk",
            reason=None,
        )
    if admit_marked_root(environment) is not None:
        return RunPlacement(folder=None, environment=environment)
    ram_root = declared.ram_folder
    facts = read_ram_facts(ram_root)
    decided = decide_placement(facts, declared.min_free_mib)
    if isinstance(decided, FellBack):
        return _on_disk(
            environment,
            lane=lane,
            disk_base=disk_base,
            why=None,
            reason=decided.reason,
        )
    sweep_dead_folders(ram_root)
    try:
        folder = create_run_folder(ram_root, declared.min_free_mib)
    except OSError as error:
        return _on_disk(
            environment,
            lane=lane,
            disk_base=disk_base,
            why=None,
            reason=f"a folder cannot be made in {ram_root}: {error.strerror or error}",
        )
    notice = (
        f"test temporary folder on RAM: {folder} (memory available "
        f"{facts.memory_available_mib} MiB, RAM mount free {facts.mount_free_mib} MiB, "
        f"floor {declared.min_free_mib} MiB)"
    )
    return RunPlacement(
        folder=folder,
        environment={**environment, "TMPDIR": folder},
        notices=(notice,),
    )


def admit_marked_root(environment: Mapping[str, str]) -> RamAdmission | None:
    """The admission of a run whose TMPDIR is a folder a test run marked; None when the TMPDIR holds no marker."""
    folder = environment.get("TMPDIR")
    if not folder:
        return None
    marker, free = read_marked_root(folder)
    if marker is None:
        return None
    return decide_test_root_admission(
        ram_backed=True, lane=False, marker=marker, free_bytes=free
    )


def _on_disk(
    environment: Mapping[str, str],
    *,
    lane: bool,
    disk_base: str,
    why: str | None,
    reason: str | None,
) -> RunPlacement:
    """The disk outcome: a new disk folder under the account, named by the line of this outcome. A lane run with no TMPDIR
    takes the lane folder that lane_run sets and names."""
    if lane and not environment.get("TMPDIR"):
        warning = (
            ()
            if reason is None
            else (
                f"WARNING: the RAM temporary folder cannot be used: {reason}; the run falls back to disk, the lane temporary folder",
            )
        )
        return RunPlacement(folder=None, environment=environment, notices=warning)
    try:
        folder = create_disk_run_folder(disk_base)
    except OSError as error:
        without = {
            key: value
            for key, value in environment.items()
            if key not in TEMPORARY_VARIABLES
        }
        return RunPlacement(
            folder=None,
            environment=without,
            notices=(
                f"WARNING: the disk temporary folder cannot be made in {disk_base}: {error.strerror or error}; "
                "the run uses the system default folder",
            ),
        )
    if reason is None:
        line = f"test temporary folder on disk: {folder} ({why})"
    else:
        line = (
            f"WARNING: the RAM temporary folder cannot be used: {reason}; "
            f"the run falls back to disk, folder {folder}"
        )
    return RunPlacement(
        folder=None,
        disk_folder=folder,
        environment={**environment, "TMPDIR": folder},
        notices=(line,),
    )

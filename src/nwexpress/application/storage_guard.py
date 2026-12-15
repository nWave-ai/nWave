"""Admits the directory a command creates, before anything is written there.

The decision is nwcore's (nwcore.lane.open.admission over the volume facts it reads): a RAM-backed or forbidden mount, or a
volume below the minimum free space, is refused. A test project inside a RAM temporary folder that a test run marked is
admitted on RAM under the floor the marker declares; a lane never is (nwcore.domain.storage.ram_test_root). This module reads
the volume and the nearest marker, and words the refusals for the commands that admit a folder, naming the configured
alternative. A mount table the operating system does not give is a warning that says the type could not be verified; it is
never a silent pass.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.storage.ram_test_root_reader import nearest_marker
from nwcore.adapters.storage.settings_reader import read_storage_policy
from nwcore.domain.storage.policy import GIB
from nwcore.domain.storage.ram_admission import Admitted, SpaceRefused
from nwcore.domain.storage.ram_test_root import decide_test_root_admission
from nwcore.domain.storage.refusal import StorageSettingsRefused
from nwcore.domain.storage.verdict import FileSystemVerdict
from nwcore.lane.open.admission import storage_notes, storage_refusal
from nwcore.lane.open.refusal_kind import RefusalKind
from nwcore.lane.open.system_ports import read_free_bytes, read_volume
from nwdes.configuration.retired_storage_keys import RETIRED_STORAGE_KEYS
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.storage.policy import StoragePolicy
    from nwcore.lane.open.lane_refused import LaneRefused


RECLAIM_COMMAND = "nwexpress lane reclaim --feature <feature> --repo-root <repository root> --trunk <trunk>"


def read_policy(root: Path | None, home: Path) -> StoragePolicy:
    """The storage policy of a command; an unusable setting is refused with the reader's words."""
    try:
        return read_storage_policy(root, home, RETIRED_STORAGE_KEYS)
    except StorageSettingsRefused as refusal:
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=refusal.what,
            why=refusal.why,
            how=refusal.how,
        ) from None


def admit_directory(
    target: Path,
    *,
    policy: StoragePolicy,
    command: str,
    configuration: Path,
    lane: bool,
) -> tuple[str, ...]:
    """Raises the refusal when target may not be created here; returns the warnings the caller must print.

    lane says whether the folder is a delivery lane (or its worktree), which a RAM-backed folder never admits. A test project
    (lane False) on RAM is admitted when a test run marked its folder and the free space meets that marker's floor.
    """
    volume = read_volume(None, target, policy)
    if volume.verdict is FileSystemVerdict.RAM_BACKED:
        admission = decide_test_root_admission(
            ram_backed=True,
            lane=lane,
            marker=nearest_marker(target),
            free_bytes=read_free_bytes(target),
        )
        if isinstance(admission, Admitted):
            return ()
        if isinstance(admission, SpaceRefused):
            raise _ram_space_words(
                target,
                command=command,
                free_mib=admission.free_mib,
                floor_mib=admission.floor_mib,
            )
    refusal = storage_refusal(volume, policy, lambda: read_free_bytes(target))
    if refusal is not None:
        raise storage_refusal_words(
            refusal,
            command=command,
            configuration=configuration,
            frees_with_reclaim=False,
        )
    return tuple(
        unverified_warning(note.fact("target")) for note in storage_notes(volume)
    )


def storage_refusal_words(
    refusal: LaneRefused,
    *,
    command: str,
    configuration: Path,
    frees_with_reclaim: bool,
) -> Refusal:
    """The WHAT, WHY and HOW of a storage refusal the decision returned, worded for the command that creates the folder."""
    target = refusal.fact("target")
    if refusal.kind is RefusalKind.STORAGE_RAM_BACKED:
        fstype = refusal.fact("fstype")
        source = refusal.fact("source")
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"{command} cannot create {target}: it is on {fstype} ({source}), a file system the storage policy forbids",
            why="a RAM-backed folder takes memory from every process on the machine, and the machine has little of it",
            how=f"remove {fstype} from storage.forbidden_filesystems in {configuration} (or in the global configuration), or give a target on a disk file system such as ~/.cache/nwave, then run {command} again",
        )
    if refusal.kind is not RefusalKind.STORAGE_SPACE_LOW:
        raise ValueError(
            f"WHAT: {refusal.kind.value} is not a storage refusal. WHY: only the storage refusals are worded here. "
            "HOW: call this function with the refusal the storage decision returned."
        )
    free = refusal.fact("free_bytes")
    probe = refusal.fact("probe")
    min_free = refusal.fact("min_free_gib")
    frees = (
        f"{RECLAIM_COMMAND} removes a finished delivery and its lane temporary folder, or "
        if frees_with_reclaim
        else ""
    )
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=f"only {free / GIB:.1f} GiB is free on {probe}; {command} needs {min_free} GiB",
        why="a full disk stops every other agent and test that shares this volume, so a delivery must not start on one that is nearly full",
        how=f"{frees}free space on that volume, or lower storage.min_free_gib in {configuration} (or in the global configuration), then run {command} again",
    )


def _ram_space_words(
    target: Path, *, command: str, free_mib: int, floor_mib: int
) -> Refusal:
    """The refusal of a test project whose RAM folder has less free space than the floor its test run declared."""
    return Refusal(
        refusal_id=RefusalId.POLICY_REFUSED,
        what=f"{command} cannot create {target}: only {free_mib} MiB is free on its RAM folder; the test run declared {floor_mib} MiB",
        why="a RAM folder takes memory from every process on the machine, so a test project must not fill it",
        how=f"free memory, or lower tests.temporary.min_free_mib in the tests declaration, then run {command} again",
    )


def unverified_warning(target: Path) -> str:
    return f"WARNING: the file system of {target} could not be verified: no readable mount table holds it; the forbidden-type check did not run"

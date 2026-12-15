"""The free space a test run needs on the volume its temporary folder is on.

Decided before the queue is entered: a run whose temporary volume is below the storage threshold starts no command. The
threshold is the storage policy the delivery commands read (the repository tier, then the global tier, then the built-in
default); the policy and the volume facts are the shared kernel's. This module words the refusal, and reads the temporary
folder from the environment the run is given, the way Python's tempfile does.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwave_ai.testrun.refusal import Refusal
from nwcore.adapters.storage.settings_reader import read_storage_policy
from nwcore.domain.storage.policy import GIB, below_minimum_free
from nwcore.domain.storage.refusal import StorageSettingsRefused
from nwcore.storage.volume import free_bytes, nearest_existing
from nwdes.configuration.retired_storage_keys import RETIRED_STORAGE_KEYS


if TYPE_CHECKING:
    from collections.abc import Mapping


RECLAIM_COMMAND = "nwexpress lane reclaim --feature <feature> --repo-root <repository root> --trunk <trunk>"
TEMPORARY_VARIABLES = ("TMPDIR", "TEMP", "TMP")


def temporary_folder_of(environment: Mapping[str, str]) -> Path:
    """The folder a child with this environment writes its temporary files to: TMPDIR, TEMP, TMP, else /tmp."""
    for name in TEMPORARY_VARIABLES:
        value = environment.get(name)
        if value:
            return Path(value)
    return Path("/tmp")


def admit_run(root: Path, home: Path, environment: Mapping[str, str]) -> Refusal | None:
    """The refusal of a run whose temporary volume is below the threshold; None when the run may start."""
    try:
        policy = read_storage_policy(root, home, RETIRED_STORAGE_KEYS)
    except StorageSettingsRefused as refusal:
        return Refusal(what=refusal.what, why=refusal.why, how=refusal.how)
    temporary = temporary_folder_of(environment)
    free = free_bytes(temporary)
    if not below_minimum_free(free, policy):
        return None
    return Refusal(
        what=f"only {free / GIB:.1f} GiB is free on {nearest_existing(temporary)}; a test run needs {policy.min_free_gib} GiB",
        why="a test run writes its temporary files into that volume, so it could fill the volume and kill the other lanes that share it",
        how=f"free space on that volume, or lower storage.min_free_gib in the repository or global configuration; to free a finished delivery and its lane temporary folder run {RECLAIM_COMMAND}, then run the tests again",
    )

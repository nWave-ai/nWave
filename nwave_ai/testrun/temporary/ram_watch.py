"""Watches a test run's RAM folder while its command runs: the user's quota, and the cap on the RAM the run holds.

The supervisor of the command asks the watch every quarter second, and once more after the command ended. The quota is
reported once, during the run, as one line. The cap is a refusal: a run whose RAM folder passes it is stopped and ends as
INDETERMINATE. The decisions (a quota line, a cap refusal) are pure; the reads of the folder and the quota are in
ram_folder.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwave_ai.testrun.refusal import Refusal
from nwave_ai.testrun.temporary.ram_folder import (
    MIB,
    folder_bytes,
    read_user_quota_free_mib,
)


if TYPE_CHECKING:
    from collections.abc import Callable


def quota_breach_line(folder: str, free_mib: int | None, floor_mib: int) -> str | None:
    """The one line that reports a quota below the floor during the run, or None when the reading is absent or holds the floor."""
    if free_mib is None or free_mib >= floor_mib:
        return None
    return (
        f"WARNING: the RAM quota of this user fell to {free_mib} MiB on {folder} during the run, below the floor of "
        f"{floor_mib} MiB. WHY: the quota caps what this user may hold on the RAM mount, so writes past it fail with "
        "Disk quota exceeded (Errno 122) and the tests report those failures as errors. HOW: stop the other runs that "
        "fill the RAM mount, or free this user's files there, or lower tests.temporary.min_free_mib; the run continues "
        "to its end."
    )


def cap_refusal(folder: str, used_bytes: int, cap_mib: int) -> Refusal | None:
    """The refusal that stops a run whose RAM folder holds more than the cap, or None while it holds no more than that."""
    if used_bytes <= cap_mib * MIB:
        return None
    return Refusal(
        what=(
            f"the RAM folder {folder} of this test run holds {used_bytes // MIB} MiB, past the cap of {cap_mib} MiB "
            "(tests.temporary.max_ram_mib); the command was stopped"
        ),
        why=(
            "the cap bounds the RAM one test run holds, because RAM is the tightest limit of the machine; a run past it "
            "is neither a pass nor a failure, so it is indeterminate"
        ),
        how=(
            "raise tests.temporary.max_ram_mib in .nwave/config.json if the machine has the memory, or run fewer workers, "
            "or stop the tests writing under TMPDIR; then run the tests again"
        ),
    )


class RamWatch:
    """The watch of one RAM folder: it reports the quota once, and returns the cap refusal while the cap is passed."""

    def __init__(
        self,
        folder: str,
        quota_floor_mib: int,
        cap_mib: int,
        notify: Callable[[str], None],
    ) -> None:
        self._folder = folder
        self._floor = quota_floor_mib
        self._cap = cap_mib
        self._notify = notify
        self._quota_reported = False

    def __call__(self) -> Refusal | None:
        self._report_quota()
        return cap_refusal(self._folder, folder_bytes(self._folder), self._cap)

    def _report_quota(self) -> None:
        if self._quota_reported:
            return
        line = quota_breach_line(
            self._folder, read_user_quota_free_mib(self._folder), self._floor
        )
        if line is not None:
            self._quota_reported = True
            self._notify(line)

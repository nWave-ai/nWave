"""The decisions of `packet --out FILE`: where a packet may be written, and what to repair when the write cannot happen.

The destination is a new file in the run's record folder, which git keeps outside the candidate. A packet written into the lane would be
part of the change the packet freezes, so the candidate would move with its own packet. --out creates a file and never replaces one. The
shell resolves the paths and reads the disk; this module decides from those facts. Each cause of a failed write has one repair text, used
by the probe before the freeze and by the write after it, so the two cannot disagree.
"""

from __future__ import annotations

import errno
import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


_NO_SPACE = frozenset({errno.ENOSPC})
_NO_PERMISSION = frozenset({errno.EACCES, errno.EPERM})
_READ_ONLY = frozenset({errno.EROFS})


def fix_for(error_number: int | None, folder: Path) -> str:
    """The repair that fits the errno the OS reported for a write into the folder; the phrase is followed by ', then run ...'."""
    if error_number in _NO_SPACE:
        return f"free space on the disk holding {folder}"
    if error_number in _READ_ONLY:
        return (
            f"make the file system holding {folder} writable (it is mounted read-only)"
        )
    if error_number in _NO_PERMISSION:
        return f"give write permission to {folder}"
    return "fix the cause named above"


def packet_file_refusal(  # noqa: PLR0913 - each argument is one fact the decision reads
    typed: str,
    target: Path,
    record_folder: Path,
    *,
    parent_is_folder: bool,
    target_is_folder: bool,
    exists: bool,
    reserved: frozenset[Path],
    writable: Callable[[], OSError | None],
    free_how: str,
) -> Refusal | None:
    """None when the packet may be written to the path. The first failing rule is the refusal, with what, why and a how that runs.

    target is the parent resolved and the final name as typed, so a symbolic link at the name is judged as itself, not followed.
    writable is called only after the destination is known to be inside the record folder; it returns the OSError of the probe, or None.
    """
    if not Path(typed).is_absolute():
        return Refusal(
            refusal_id=RefusalId.USAGE_INVALID,
            what=f"--out {typed} is not an absolute path",
            why="a relative path is taken against the directory the command runs in, which may be the primary checkout and not the delivery",
            how=free_how,
        )
    if target.name in ("", ".", ".."):
        return Refusal(
            refusal_id=RefusalId.USAGE_INVALID,
            what=f"--out {typed} does not name a file",
            why="packet writes one file, and a folder name or a dot is not one",
            how=free_how,
        )
    if not target.is_relative_to(record_folder):
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"--out {typed} is not inside {record_folder}, the run's record folder, so the packet is not written there",
            why="a packet written into the lane is part of the change it freezes: the candidate would move with its own packet, and its verdict could never hold; git keeps the record folder outside the candidate",
            how=free_how,
        )
    if target in reserved:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"--out {typed} is a file the run keeps as its record",
            why="the review log and the journal are the run's record; --out never writes over them",
            how=free_how,
        )
    if not parent_is_folder:
        return Refusal(
            refusal_id=RefusalId.MISSING_FACT,
            what=f"the folder of --out {typed} does not exist",
            why="packet writes one file and does not create folders",
            how=free_how,
        )
    if target_is_folder:
        return Refusal(
            refusal_id=RefusalId.USAGE_INVALID,
            what=f"--out {typed} is a folder",
            why="packet writes one file, and a folder holds no packet",
            how=free_how,
        )
    if exists:
        return Refusal(
            refusal_id=RefusalId.POLICY_REFUSED,
            what=f"--out {typed} already exists; --out creates a new file and never replaces one, whatever the file holds",
            why="a file that is already there may be the run's earlier output or someone's work; a heading inside it does not show that this command wrote it, and a symbolic link is not followed, so the entry is left as it is",
            how=(
                f"delete {typed} yourself with rm -- {shlex.quote(typed)} and run the same command again, "
                f"or choose a name that is free in {record_folder}: {free_how}"
            ),
        )
    failure = writable()
    if failure is not None:
        return Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"the folder {target.parent} cannot take a new file: {failure.strerror}",
            why="the packet is written there after the candidate is frozen, so a folder that cannot take it is refused before the freeze",
            how=f"{fix_for(failure.errno, target.parent)}, then run {free_how}",
        )
    return None


def unresolvable_refusal(
    typed: str, cause: BaseException, free_how: str, print_how: str
) -> Refusal:
    """The refusal of a destination whose folders cannot be resolved: a symbolic-link loop, or a folder that cannot be read.

    Without the resolved folder the destination cannot be judged against the record folder, so nothing is frozen and nothing is written.
    """
    return Refusal(
        refusal_id=RefusalId.WRITE_FAILED,
        what=(
            f"--out {typed} cannot be resolved: a folder on its path is a symbolic link loop or cannot be read ({cause})"
        ),
        why=(
            "the destination is judged against the run's record folder only through its resolved folders; without them it cannot be "
            "told whether the packet would land inside the record folder, so nothing is frozen and no file is written"
        ),
        how=(
            f"choose a destination whose folders resolve, for example {free_how}, or print the packet without --out: {print_how}"
        ),
    )


def write_failure_refusal(  # noqa: PLR0913 - each argument is one fact the message reads
    error: OSError,
    typed: str,
    target_exists: bool,
    folder: Path,
    *,
    free_how: str,
    retry_how: str,
) -> Refusal:
    """The refusal of a packet write that failed after the candidate was frozen.

    write_atomic-style replacement is not used any more, so an existing destination is one the no-replace publish found: it is left as
    it was. The how line fits the errno the OS reported.
    """
    cause = error.strerror or str(error)
    if target_exists:
        left = f"the file at {typed} was left as it was"
        how = f"{fix_for(error.errno, folder)}, then run {free_how}"
    else:
        left = f"no file was written at {typed}"
        how = f"{fix_for(error.errno, folder)}, then run {retry_how}"
    return Refusal(
        refusal_id=RefusalId.WRITE_FAILED,
        what=(
            f"--out {typed} could not be written: {cause}; the candidate is already frozen in review.jsonl, and {left}"
        ),
        why=(
            "the candidate is frozen before its packet file is written, so the freeze stays in review.jsonl after a failed write; "
            "once the cause is fixed, the same command writes the packet for that same candidate and adds no packet event"
        ),
        how=how,
    )


def link_unsupported_refusal(error: OSError, typed: str, print_how: str) -> Refusal:
    """The refusal of a file system that does not allow the hard link that publishes --out. No file was written at the destination.

    The record folder is the run's workspace and --out cannot move it, so the repair named is the packet printed without --out, for the
    same candidate; it writes nothing and adds no packet event.
    """
    return Refusal(
        refusal_id=RefusalId.WRITE_FAILED,
        what=(
            f"--out {typed} was not written: the file system of the record folder refused the hard link that publishes it "
            f"({error.strerror}); the candidate is already frozen in review.jsonl, and no file was written at {typed}"
        ),
        why=(
            "--out publishes a packet by a hard link, so it never replaces a file; a file system without hard links cannot take --out, "
            "and the folder's permissions are not the cause"
        ),
        how=f"print the packet without --out, which prints it for the same candidate: {print_how}",
    )


def written_report(out: str, lines: Sequence[str]) -> tuple[str, str]:
    """What packet --out prints once it has written: the path it wrote, and the candidate identity line the packet froze."""
    identity = next(line for line in lines if line.startswith("candidate: "))
    return (f"packet: {out}", identity)

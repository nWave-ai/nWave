"""The working directories the operating system shows, read from the process table root (/proc on Linux) through the link of
each <pid>/cwd. An entry that has ended between the listing and the read is skipped. An entry whose link cannot be read is
counted by whose process it is: a process of the reader's own user or of root is unknown, one of another user is foreign.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.domain.arguments.checks import refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.process_table_read import ProcessTableRead


if TYPE_CHECKING:
    from pathlib import Path


@refused_by_value
def read_process_table(root: Path) -> ProcessTableRead:
    """The readable working directories under root and the counts of the entries whose link could not be read. A root that
    is not a folder is one unknown entry: nothing can be shown free of holders."""
    named = exact_path(root, "read_process_table", "root")
    if not named.is_dir():
        return ProcessTableRead((), 1, ())
    own = os.getuid()
    holders: list[Path] = []
    unknown = 0
    foreign: list[int] = []
    for entry in named.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            holders.append(resolve_location((entry / "cwd").readlink()))
        except FileNotFoundError:
            continue
        except OSError:
            try:
                owner = entry.stat().st_uid
            except FileNotFoundError:
                continue
            if owner in (own, 0):
                unknown += 1
            else:
                foreign.append(owner)
    return ProcessTableRead(tuple(sorted(holders)), unknown, tuple(sorted(foreign)))

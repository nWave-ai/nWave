"""The one funnel of the writes of a root: a relative path string under a destination root, checked component by component before any
write, with the refusal naming the component and the remedy.

A path that is not a plain relative path (empty, absolute, a '.' or '..' part, a backslash) is refused as data. A path whose
components are plain folders above a plain file (or absent) is returned as the path to write. A link or a file or folder in the
way is refused: the write would otherwise land outside the root, or replace another file.

The walk reads the file system with lstat and never follows a link. It does not check the components of the root itself:
callers that write the root check the root's own name with the leaf-folder option, as the second mode does for its workspace.

Trust boundary. The root is the path the caller names (for the second mode, the workspace as --workspace gives it). Everything
below the root is untrusted and checked here, component by component, for every write. The ancestors of the root are resolved by
the operating system from a path the caller typed, so a linked ancestor (a linked projects folder, for example) is accepted: the
legacy writer walks only below its root in the same way. Declared limits: a component created between this check and the write (a
race) is not seen; reads are not funnelled, so a read follows a link below the root (it writes nothing).
"""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING

from nwcore.paths.blocker import SYMLINK
from nwcore.paths.first_blocker import first_blocker
from nwcore.paths.local_path import local_path
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from nwcore.paths.blocker import Blocker
    from nwcore.result.outcome import Refused


def destination(
    root: Path,
    relative: str,
    *,
    rerun: str,
    leaf_folder: bool = False,
    observe: Callable[[str], str] | None = None,
) -> Built[Path] | Refused:
    """The path of the write, under root, when no component of relative is a link or the wrong kind. rerun is the command the
    HOW line runs again after the remedy. leaf_folder says the last component is a folder the write creates or enters.
    observe, when given, is the no-follow observation of one component (see first_blocker); without it each component is
    read with lstat, exactly as before."""
    if not local_path(relative):
        return refuse(
            f"the path '{relative}' is not a plain relative path",
            "a write is confined to the folder it is given: the path must be relative, with no empty, '.' or '..' part and no backslash",
            f"give a plain relative path under '{root}'; then re-run: {rerun}",
        )
    parts = tuple(relative.split("/"))
    blocker = first_blocker(root, parts, leaf_folder=leaf_folder, observe=observe)
    if blocker is None:
        return Built(root.joinpath(*parts))
    return _blocked(relative, blocker, rerun)


def _blocked(relative: str, blocker: Blocker, rerun: str) -> Refused:
    path = shlex.quote(str(blocker.path))
    if blocker.reason == SYMLINK:
        how = f"remove the symbolic link: rm -- {path}; then re-run: {rerun}"
    else:
        how = f"move {path} aside; then re-run: {rerun}"
    return refuse(
        f"'{blocker.path}' is {blocker.reason}, on the path of '{relative}'",
        "a write reaches its file through a path of plain folders ending in a plain file or nothing; a link or a file in the way "
        "would send the write outside the workspace or replace another file, so nothing is written",
        how,
    )

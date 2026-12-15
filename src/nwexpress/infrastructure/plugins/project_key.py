"""The key "plugins" of the project's configuration: the plugins in effect, read and written through the one configuration reader
and writer of nwcore. Nothing here names or reads the configuration file, and nothing here creates a folder: the shared writer
creates the configuration folder of the repository root, where the shared reader locates the file, so a switch made in a linked
worktree writes the main checkout's configuration and leaves no folder in the worktree.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.tier_files import read_configuration
from nwcore.configuration.tier_write import write_repository_key
from nwcore.result.outcome import Refused
from nwexpress.configuration.keys import PLUGINS
from nwexpress.configuration.mode import NWEXPRESS_TABLE
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path


def _refusal(refused: Refused) -> Refusal:
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what="; ".join(defect.what for defect in refused.defects),
        why="the plugins in effect are read from the project's configuration",
        how="; ".join(defect.how for defect in refused.defects),
    )


def read_plugins_key(project_root: Path) -> list[str] | None:
    """The plugin names the key lists, or None when the key is absent."""
    read = read_configuration(NWEXPRESS_TABLE, project_root, None, None)
    if isinstance(read, Refused):
        raise _refusal(read)
    value = read.value.values.get(PLUGINS)
    return None if value is None else list(value)


def write_plugins_key(project_root: Path, names: list[str]) -> None:
    """Sets the key to the names, keeping every other key of the configuration."""
    written = write_repository_key(project_root, PLUGINS, list(names))
    if isinstance(written, Refused):
        raise _refusal(written)

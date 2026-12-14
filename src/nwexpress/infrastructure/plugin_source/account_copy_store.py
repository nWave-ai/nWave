"""The account copy of a plugin version: the folder ~/.nwave/plugins/NAME/VERSION, replaced as one folder.

The files are written into VERSION.staging beside it; an existing VERSION is renamed to VERSION.retired; the staging folder is
renamed to VERSION; the retired folder is removed. Renaming over a folder fails on Windows, which is why the old folder is
retired first. A staging or retired folder left by an interrupted add is removed before a new install. The loader reads only the
folder named VERSION, so a reader sees the old copy or the new one, never a mixture (design law L12). Every folder operation
reads its folder from the location row of the plugins folder at the call.

The failure seam (design L12, "the injected failure is a seam of the store constructor"): the optional step callable is called
with the name of each point of install, in order, before the effect that follows it:

- "before_stage": before the staging folder is created;
- "staged": after the new files are written into the staging folder, before the old folder moves away;
- "retired": after the old folder moved to retired (or found absent), before the staging folder is renamed to VERSION;
- "promoted": after the staging folder became VERSION, before the retired folder is removed.

The seam holds no process-wide state: it is one callable kept by the instance. A step that raises stops install at that point,
which is how the tests observe each interruption; production constructs the store without a step.
"""

from __future__ import annotations

import secrets
import shutil
from typing import TYPE_CHECKING

from nwcore.adapters.atomic_writes import write_atomic
from nwexpress.configuration.locations import LOCATIONS


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from nwexpress.domain.plugin_name import PluginName
    from nwexpress.domain.plugin_version import PluginVersion


class AccountCopyStore:
    def __init__(
        self, home: Path, *, step: Callable[[str], None] | None = None
    ) -> None:
        self._home = home
        self._step = step

    def _reach(self, point: str) -> None:
        if self._step is not None:
            self._step(point)

    def install(
        self, name: PluginName, version: PluginVersion, files: Mapping[str, bytes]
    ) -> None:
        self._reach("before_stage")
        base = self._home.joinpath(*LOCATIONS.segments("home.plugins"), name.value)
        folder = base / version.value
        staging = base / f"{version.value}.staging"
        retired = base / f"{version.value}.retired"
        shutil.rmtree(
            self._home.joinpath(
                *LOCATIONS.segments("home.plugins"),
                name.value,
                f"{version.value}.staging",
            ),
            ignore_errors=True,
        )
        shutil.rmtree(
            self._home.joinpath(
                *LOCATIONS.segments("home.plugins"),
                name.value,
                f"{version.value}.retired",
            ),
            ignore_errors=True,
        )
        self._home.joinpath(
            *LOCATIONS.segments("home.plugins"), name.value, f"{version.value}.staging"
        ).mkdir(parents=True)
        for file_name, data in files.items():
            write_atomic(staging / file_name, data, mode=0o644)
        self._reach("staged")
        if folder.exists():
            folder.rename(retired)
        self._reach("retired")
        staging.rename(folder)
        self._reach("promoted")
        shutil.rmtree(
            self._home.joinpath(
                *LOCATIONS.segments("home.plugins"),
                name.value,
                f"{version.value}.retired",
            ),
            ignore_errors=True,
        )

    def _folders(
        self, name: PluginName, version: PluginVersion
    ) -> tuple[Path, Path, Path, Path, Path]:
        base = self._home.joinpath(*LOCATIONS.segments("home.plugins"), name.value)
        return (
            base / version.value,
            base / f"{version.value}.held",
            base / f"{version.value}.staging",
            base / f"{version.value}.retired",
            base,
        )

    def hold(self, name: PluginName, version: PluginVersion) -> None:
        """Moves the copy of one version to a held folder, whatever it holds and whether or not it can be read, so a refused add puts it back byte for byte.
        A held folder an interrupted add left is never deleted by an add: it is renamed to a new name beside the copy, and only the removal of the plugin deletes it."""
        folder, held, _, _, _ = self._folders(name, version)
        if held.exists() or held.is_symlink():
            held.rename(held.with_name(f"{held.name}-{secrets.token_hex(4)}"))
        if folder.exists() or folder.is_symlink():
            folder.rename(held)

    def unhold(self, name: PluginName, version: PluginVersion) -> None:
        """Takes the new copy away and puts the held one back; with nothing held, the version has no copy afterwards."""
        folder, held, _, _, _ = self._folders(name, version)
        self._discard(name, version, held=False)
        if held.exists() or held.is_symlink():
            held.rename(folder)

    def release(self, name: PluginName, version: PluginVersion) -> None:
        """Drops the held copy once the add is complete."""
        shutil.rmtree(
            self._home.joinpath(
                *LOCATIONS.segments("home.plugins"),
                name.value,
                f"{version.value}.held",
            ),
            ignore_errors=True,
        )

    def remove(self, name: PluginName, version: PluginVersion) -> None:
        """Deletes the copy of one version, its staging and retired folders, the held folders an interrupted add left, and the plugin's folder when it holds nothing else."""
        self._discard(name, version, held=True)

    def _discard(self, name: PluginName, version: PluginVersion, *, held: bool) -> None:
        base = self._home.joinpath(*LOCATIONS.segments("home.plugins"), name.value)
        names = [f"{version.value}{suffix}" for suffix in ("", ".staging", ".retired")]
        if held and base.is_dir():
            names += sorted(entry.name for entry in base.glob(f"{version.value}.held*"))
        for folder_name in names:
            shutil.rmtree(
                self._home.joinpath(
                    *LOCATIONS.segments("home.plugins"), name.value, folder_name
                ),
                ignore_errors=True,
            )
        if base.is_dir() and not any(base.iterdir()):
            base.rmdir()

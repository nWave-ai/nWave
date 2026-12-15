"""What a test run was given for its temporary folder: its environment, the RAM folder it made (None when it made none), the
disk folder it made (None when it made none), and the lines the run must print. The folders are removed by release when the
run ends, whatever its outcome."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwave_ai.testrun.temporary.ram_folder import (
    remove_disk_run_folder,
    remove_run_folder,
)


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class RunPlacement:
    folder: str | None
    environment: Mapping[str, str]
    notices: tuple[str, ...] = ()
    disk_folder: str | None = None

    @property
    def on_ram(self) -> bool:
        return self.folder is not None

    def release(self) -> None:
        if self.folder is not None:
            remove_run_folder(self.folder)
        if self.disk_folder is not None:
            remove_disk_run_folder(self.disk_folder)

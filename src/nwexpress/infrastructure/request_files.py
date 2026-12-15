"""The files the request step touches: the standing-block template in the checkout, and the REQUEST file of the run's state.

The REQUEST file is a state fact of the run: RequestFile is a StateStorePort (nwcore.ports.state_store_port), read returns the
text or None, apply writes the whole text in one atomic step and returns it.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.adapters.atomic_writes import write_atomic
from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.package_paths import PackagePaths


class RequestFiles:
    def __init__(self, template: Path = PackagePaths.REQUEST_TEMPLATE) -> None:
        self._template = template

    def read_template(self) -> str:
        try:
            return self._template.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise Refusal(
                refusal_id=RefusalId.INPUT_UNREADABLE,
                what=f"the standing-block template {self._template} cannot be read: {error}",
                why="the standing rules of every request come from this one file, so no request can be written without it",
                how=f"restore {self._template} in the nwexpress checkout",
            ) from None


class RequestFile:
    """The REQUEST file in the state folder of the run (row feature.nwexpress.request)."""

    def __init__(self, state: Path) -> None:
        self.path = state / LOCATIONS.segments("feature.nwexpress.request")[-1]

    def exists(self) -> bool:
        return self.path.is_file()

    def read(self) -> str | None:
        return self.path.read_text(encoding="utf-8") if self.exists() else None

    def apply(self, text: str) -> str:
        """Creates the state folder when it is missing, then writes the request in one step: a reader sees the old file or the new one."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(self.path, text.encode("utf-8"))
        return text

"""The flow pack source: the entry file of one pack folder, read through the read-file port and given to the pure flow reader.

The folder holds one entry file, flow.toml. The source asks the port for that path and no other, so the port is the only effect.
An unreadable entry file is a refusal that names the path and the operating system's reason; nothing is raised.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.flow.flow_reader import read_flow
from nwcore.ports.file_unavailable import FileUnavailable
from nwcore.result.checks import checked
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from nwcore.domain.flow.flow import Flow
    from nwcore.domain.flow.vocabulary import Vocabulary
    from nwcore.mode.kind_registry import KindRegistry
    from nwcore.ports.read_file_port import ReadFilePort
    from nwcore.result.outcome import Built, Refused


ENTRY_FILE = "flow.toml"


class FlowPackSource:
    def __init__(self, folder: str, reader: ReadFilePort) -> None:
        self._entry = str(Path(folder) / ENTRY_FILE)
        self._reader = reader

    def load(
        self, registry: KindRegistry, vocabulary: Vocabulary
    ) -> Built[Flow] | Refused:
        content = self._reader.read(self._entry)
        if isinstance(content, FileUnavailable):
            return checked(
                None,
                [
                    Defect(
                        f"the flow pack's entry file cannot be read: {content.reason}",
                        "a flow pack is read through its entry file, and no other file of the pack is read before it",
                        f"give the process read access to '{self._entry}', or point the composition root at the folder that holds {ENTRY_FILE}",
                        origin=f"entry {self._entry}",
                    )
                ],
            )
        return read_flow(content.data, self._entry, registry, vocabulary)

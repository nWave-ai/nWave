"""The refusal of the plugin copies in use: every defect of every plugin, each with what, why and how, in one refusal.

A verb that prints the plugin list shows each defect as one WHAT, WHY and HOW line. A verb that runs a flow of a plugin converts
the refusal to the shared refusal, whose WHAT names every defect, so no defect is lost on the way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwexpress.domain.manifest_defect import ManifestDefect


class PluginFolderRefusal(Exception):
    def __init__(self, defects: list[ManifestDefect]) -> None:
        self.defects = tuple(defects)
        super().__init__("; ".join(defect.what for defect in self.defects))


def as_refusal(error: PluginFolderRefusal) -> Refusal:
    """The shared refusal of the same defects: the WHAT names every defect, the HOW says how to fix each."""
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what="; ".join(defect.what for defect in error.defects),
        why="a plugin is refused at load, and every defect of every plugin is listed",
        how="; ".join(defect.how for defect in error.defects),
    )

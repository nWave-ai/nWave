"""The two settings every workspace decision reads: the tool's wording and the host's path flavour."""

from dataclasses import dataclass

from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.paths.path_flavour import PathFlavour


@dataclass(frozen=True)
class WorkspaceRules:
    """The wording a workspace refusal reads, and the path flavour its containment is decided by."""

    wording: ExamineWording
    flavour: PathFlavour

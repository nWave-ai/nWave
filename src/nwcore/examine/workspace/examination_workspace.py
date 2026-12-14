"""A verified examination workspace and the public files it projects."""

from dataclasses import dataclass, field

from nwcore.examine.suites.project_setup import ProjectSetup
from nwcore.paths.path_flavour import PathFlavour


@dataclass(frozen=True)
class ExaminationWorkspace:
    """A verified examination workspace: its path, the names of its public projection, and the path flavour of the host that
    verified it. The flavour is a fact the caller passes in, so a projection of the workspace reads no platform of its own.
    The setup is what the project declares it can run, so the prompt can say it."""

    path: str
    index: tuple[str, ...]
    flavour: PathFlavour
    setup: ProjectSetup = field(default_factory=ProjectSetup)

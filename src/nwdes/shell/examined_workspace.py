"""The workspace an examine verb acts on, once it was inspected: where the candidate is, where the workspace is, and its public projection."""

from dataclasses import dataclass
from pathlib import Path

from nwcore.examine.workspace.public_projection import PublicProjection


@dataclass(frozen=True)
class ExaminedWorkspace:
    """The candidate checkout, the real path of the inspected workspace and the projection it was inspected against."""

    root: Path
    workspace: Path
    public: PublicProjection

"""The state a call holds once it has entered an initialized workspace: the workspace, its workflow, its journal and the run it names.

The verb runner passes it from the entry of the workspace to the workspace stage without reading it; the route rows of the
workspace stage read it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwexpress.infrastructure.run_identity import RunIdentity
    from nwexpress.infrastructure.workspace import Workspace


@dataclass(frozen=True)
class WorkspaceEntry:
    workspace: Workspace
    workflow: object
    journal: Journal
    identity: RunIdentity
    schema: bytes

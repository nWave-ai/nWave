"""Which state strategy a workspace uses: document (one JSON file per fact) or journal (records of a journal file of the fact).

The key state.strategy is read where a workspace is created, from the repository tier and then the global tier, and the
default is document. The closed words are declared once, with the key's check. A workspace on the default keeps no strategy
file: the file's absence is the document strategy, so workspaces created before the key existed are read as they always were.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwexpress.configuration.checks import DOCUMENT, STATE_STRATEGIES
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure import declared_tiers


if TYPE_CHECKING:
    from pathlib import Path

    from nwexpress.infrastructure.workspace import Workspace


def declared_strategy(project_root: Path, home: Path) -> str:
    """The strategy the repository tier, then the global tier, declares; document when neither declares one."""
    for tier in (REPOSITORY, GLOBAL):
        declared = declared_tiers.state_strategy_declared(project_root, home, tier)
        if declared is not None:
            return declared
    return DOCUMENT


def read_strategy(workspace: Workspace) -> str:
    """The strategy the workspace was created with; a workspace without the file uses the document strategy."""
    path = workspace.strategy_path
    if not path.is_file():
        return DOCUMENT
    word = path.read_text(encoding="utf-8").strip()
    if word not in STATE_STRATEGIES:
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=f"{path} names the state strategy {word!r}",
            why="a workspace keeps its state with the document or the journal strategy, and with no other",
            how=f"Remove {path} to use the document strategy, or create the workspace again with init.",
        )
    return word


def write_strategy(workspace: Workspace, strategy: str) -> None:
    """Records the strategy of a new workspace. The default writes nothing: the file's absence is the default."""
    if strategy != DOCUMENT:
        workspace.strategy_path.write_text(strategy + "\n", encoding="utf-8")

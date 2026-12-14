"""The git and filesystem facts a start decides on, read by the shell before the decision.

None means the fact was not read because a precondition it depends on does not hold (for example the
epic is missing, so no lane path exists to test). The decision reports only the defects it can decide.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class StartFacts:
    root_ignored: bool | None
    lane_path_free: bool | None
    branch_free: bool | None
    trunk_tip: str | None
    counted: tuple | None = None

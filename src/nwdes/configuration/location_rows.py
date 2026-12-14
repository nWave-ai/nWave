"""The nwdes location rows: the folders nwdes decides, given as data from the nwdes package (ADR-CORE-003 A2, A5 P15).

feature is the key row of the feature folder: its value is the configuration key nwdes.feature.directory. The draft folder
and the examine and approval scratch folders are rows below it or at the system temporary folder. git.private is the
private folder of a lane, the path git answers for --git-path nwdes; its children are the commit lock and the examine
workspaces.
"""

from nwcore.domain.location.location_kind import LocationKind
from nwcore.domain.location.location_row import LocationRow


NWDES_LOCATION_ROWS = (
    LocationRow("feature", LocationKind.KEY, "nwdes.feature.directory"),
    LocationRow(
        "feature.drafts", LocationKind.CHILD, ".nwdes-drafts", parent="feature"
    ),
    LocationRow("feature.runs", LocationKind.CHILD, "runs", parent="feature"),
    LocationRow("git.private", LocationKind.GIT_DERIVED, "nwdes"),
    LocationRow(
        "git.private.commit_lock",
        LocationKind.CHILD,
        "commit.lock",
        parent="git.private",
    ),
    LocationRow(
        "git.private.workspaces", LocationKind.CHILD, "workspaces", parent="git.private"
    ),
    LocationRow("examine.scratch", LocationKind.SYSTEM, "nwdes-examine-"),
    LocationRow(
        "examine.scratch.suites",
        LocationKind.CHILD,
        "suite-output",
        parent="examine.scratch",
    ),
    LocationRow("approval.scratch", LocationKind.SYSTEM, "nwdes-approval-"),
    LocationRow("working.scratch", LocationKind.SYSTEM, "nwdes-working-"),
    LocationRow("candidate.scratch", LocationKind.SYSTEM, "nwdes-candidate-"),
)

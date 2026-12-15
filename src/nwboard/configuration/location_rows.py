"""The nwboard location rows: the store folder of a project's board and the Backlog.md folders it writes (ADR-CORE-003 A2, A5 P15).

board is the store folder, a child of the configuration folder of the main checkout; NWBOARD_HOME overrides it and is
not a row. kanban is the Backlog.md folder the board keeps under the store; backlog holds its task files, with the
tasks and completed shelves, and the archive shelf of parked tasks. Each folder's name is the row's segment, so no
folder name is written in the board's code.
"""

from nwcore.domain.location.location_kind import LocationKind
from nwcore.domain.location.location_row import LocationRow


NWBOARD_LOCATION_ROWS = (
    LocationRow("board", LocationKind.CHILD, "board", parent="configuration"),
    LocationRow("board.kanban", LocationKind.CHILD, "kanban", parent="board"),
    LocationRow(
        "board.kanban.backlog",
        LocationKind.CHILD,
        "backlog",
        parent="board.kanban",
    ),
    LocationRow(
        "board.kanban.backlog.tasks",
        LocationKind.CHILD,
        "tasks",
        parent="board.kanban.backlog",
    ),
    LocationRow(
        "board.kanban.backlog.completed",
        LocationKind.CHILD,
        "completed",
        parent="board.kanban.backlog",
    ),
    LocationRow(
        "board.kanban.backlog.archive",
        LocationKind.CHILD,
        "archive",
        parent="board.kanban.backlog",
    ),
    LocationRow(
        "board.kanban.backlog.archive.tasks",
        LocationKind.CHILD,
        "tasks",
        parent="board.kanban.backlog.archive",
    ),
)

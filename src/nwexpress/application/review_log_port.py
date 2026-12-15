"""The driven port of the application layer for the review log of a workspace: reading it and appending one event.

The application decides on the log and the events it writes; the infrastructure review store is the adapter that reads
and appends the file, and the composition root hands that adapter to the application. The caller holds the workspace
lock while it reads, decides and appends.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol


if TYPE_CHECKING:
    from nwcore.review.review_log import Event, ReviewLog
    from nwexpress.infrastructure.workspace import Workspace


class ReviewLogPort(Protocol):
    def read(self, workspace: Workspace) -> ReviewLog: ...
    def append(self, workspace: Workspace, event: Event) -> None: ...

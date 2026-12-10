"""What a record reads from the workspace while the journal lock is held: the pause answers and the review log. The size
and the interactive flag are read once, when the recorder is made. No finding reopens a step, so no step names are read."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.infrastructure.person_answer_store import PersonAnswerStore


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.mode import Mode, Size
    from nwcore.review.review_log import ReviewLog
    from nwexpress.application.review_log_port import ReviewLogPort
    from nwexpress.domain.person_answer import PersonAnswer
    from nwexpress.infrastructure.workspace import Workspace


class WorkspaceRecordView:
    def __init__(
        self,
        workspace: Workspace,
        workflow: Mode,
        size: Size | None,
        review_log: ReviewLogPort,
        *,
        interactive: bool,
    ) -> None:
        self._workspace = workspace
        self._workflow = workflow
        self._answers = PersonAnswerStore(workspace)
        self._review_log = review_log
        self.size = size
        self.interactive = interactive

    def answers(self) -> tuple[PersonAnswer, ...]:
        return self._answers.read()

    def review(self) -> ReviewLog:
        return self._review_log.read(self._workspace)

    def reopened(self, after: Journal, log: ReviewLog) -> frozenset[str]:
        return frozenset()

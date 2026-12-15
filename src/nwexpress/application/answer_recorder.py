"""Records the person's answer to the pause that the journal awaits. The journal lock is held while the pause is read
and the answer is written, so an answer and a record never interleave on one workspace.

The awaited pause is the question the nwcore handoff view asks of the journal, and the decision on the reply is the
nwcore answer kind. What is kept here is the answer.
What it proves: an answer is kept only for the pause that is awaited at that moment, with its text and its author.
What it does not prove: that the person who gave the answer is the person named, since the tool keeps the id given.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.how_line import HowLine
from nwexpress.domain.person_answer import PersonAnswer
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.person_answer_store import PersonAnswerStore
from nwexpress.infrastructure.run_journal import run_journal
from nwexpress.infrastructure.size_state import current_declaration, size_state
from nwexpress.infrastructure.workspace_mode import WorkspaceMode


if TYPE_CHECKING:
    from nwcore.mode import Mode, Size
    from nwexpress.infrastructure.workspace import Workspace


class AnswerRecorder:
    def __init__(self, workspace: Workspace, workflow: Mode, how: HowLine) -> None:
        self._workspace = workspace
        self._workflow = workflow
        self._journal = run_journal(workspace)
        self._answers = PersonAnswerStore(workspace)
        self._how = how

    def answer(self, author: str, text: str) -> PersonAnswer:
        # nwcore.mode and nwcore.handoff are imported inside the method: a command that never answers (help, next, status)
        # must not load them.
        from nwcore.handoff import HandoffView
        from nwcore.handoff.answer_kind import AnswerKind
        from nwcore.mode import RunMode

        # The size is read before the journal session opens: a journal strategy reads the journal under its own lock.
        declaration = current_declaration(size_state(self._workspace))
        with self._journal.exclusive() as session:
            journal = session.snapshot()
            size: Size | None = None
            if self._workflow.sized and declaration is not None:
                size = declaration.size
            mode = WorkspaceMode(self._workspace).read()
            pause = HandoffView.fold(
                self._workflow, size, journal.records
            ).pending_pause(
                self._answers.read(), interactive=mode == RunMode.INTERACTIVE
            )
            kind = AnswerKind.decide(pause is not None, author, text)
            if kind is AnswerKind.NOTHING_AWAITED:
                raise Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what="nothing awaits an answer: the last record is not a pause of the declared size, or it is answered",
                    why="an answer answers one pause of interactive mode; in auto mode, and after an answer, nothing is asked",
                    how=self._how.command("status", *self._how.run_args()),
                )
            recorded = PersonAnswer.from_decision(kind, pause, author, text)
            self._answers.apply(recorded)
        return recorded

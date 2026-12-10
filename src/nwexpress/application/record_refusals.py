"""The wording of the refusals the record engine decides in its preconditions and its admission: the what, why and how
lines the record has always shown. The engine states the facts; this module words them, and the how line of each
refusal names the command the executor runs next.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.journal.journal_without_final_newline import (
    JournalWithoutFinalNewline,
)
from nwcore.engine.awaiting_answer import AwaitingAnswer
from nwcore.engine.blocked_step import BlockedStep
from nwcore.engine.closing_incomplete import ClosingIncomplete
from nwcore.engine.inadmissible_record import InadmissibleRecord
from nwcore.engine.malformed_submission import MalformedSubmission
from nwcore.engine.repeated_step import RepeatedStep
from nwcore.engine.replay_does_not_settle import ReplayDoesNotSettle
from nwcore.engine.size_undeclared import SizeUndeclared
from nwcore.engine.step_not_due import StepNotDue
from nwcore.engine.unknown_step import UnknownStep
from nwexpress.application.step_admission import StepAdmission
from nwexpress.domain.fault import Fault
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.mode import Mode, StepSpec
    from nwexpress.application.how_line import HowLine


class RecordRefusals:
    def __init__(self, directory: Path, workflow: Mode, how: HowLine) -> None:
        self._directory = directory
        self._workflow = workflow
        self._how = how

    def of(self, payload: object, step: StepSpec | None) -> Refusal:
        match payload:
            case UnknownStep(step_id=step_id):
                return Refusal(
                    refusal_id=RefusalId.DANGLING_REFERENCE,
                    what=f"unknown step '{step_id}'",
                    why=f"steps come from the schema: {', '.join(self._workflow.ids)}",
                    how=self._next_how(),
                )
            case MalformedSubmission(what=what, help=help_text):
                return Refusal(
                    refusal_id=RefusalId.PART_INVALID,
                    what=what,
                    why=help_text,
                    fault=Fault.SYNTAX,
                )
            case RepeatedStep(step_id=step_id, revision=revision):
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what=f"step '{step_id}' is already recorded (revision {revision}) and does not repeat",
                    why=f"'{step_id}' is recorded once so that its values stay the single record later steps rely on",
                    how=self._next_how(),
                )
            case SizeUndeclared(step_id=step_id):
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what=f"no size is declared for this delivery, so '{step_id}' cannot be recorded",
                    why="the size decides which steps are due; a sized delivery declares its size before its first record",
                    how=self._how.command(
                        "work",
                        "set",
                        *self._how.run_args(),
                        "--size",
                        "<S, M or L>",
                        "--why",
                        "<one sentence>",
                    ),
                )
            case StepNotDue(step_id=step_id, size=size, due=due):
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what=f"step '{step_id}' is not due for size {size}: size {size} makes due {', '.join(due)}",
                    why="a step the declared size skips is never recorded for it, so the record does not claim work the size did not ask for",
                    how=self._how.command(
                        "work",
                        "set",
                        *self._how.run_args(),
                        "--size",
                        "<a size that makes it due>",
                        "--why",
                        "<one sentence>",
                    ),
                )
            case ClosingIncomplete(step_id=step_id, size=size, missing=missing):
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what=f"'{step_id}' closes size {size}, but these due steps are not recorded: {', '.join(missing)}",
                    why="the closing step says the delivery is done; a delivery with due steps still open is not done",
                    how=self._next_how(),
                )
            case AwaitingAnswer(step_id=step_id, after_step=after_step):
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what=f"step '{step_id}' waits: awaiting the person's answer to the pause after '{after_step}'",
                    why="interactive mode asks the person after each pause step of the size, so they decide before the next step is recorded",
                    how=self._how.command(
                        "answer",
                        *self._how.run_args(),
                        "--author",
                        "<the person's id>",
                        "--text",
                        "<the answer>",
                    ),
                )
            case BlockedStep(step_id=step_id, help=help_text, unmet=unmet):
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what=f"step '{step_id}' is blocked: needs {', '.join(unmet)} recorded first",
                    why=help_text,
                    how=self._next_how(),
                )
            case InadmissibleRecord(refusal=refusal):
                assert step is not None, (
                    "an admission refusal names the step it refused"
                )
                return StepAdmission.refusal_of(step, refusal)
            case ReplayDoesNotSettle():
                return Refusal(
                    refusal_id=RefusalId.STEP_REFUSED,
                    what="replay does not settle: a step keeps going stale after it is recorded again",
                    why="each replayed record must leave no earlier step newer than itself; the needs of the schema may be cyclic",
                    how=self._next_how(),
                )
            case JournalWithoutFinalNewline() as journal_refusal:
                return Refusal(
                    refusal_id=RefusalId.HANDOFF_INVALID,
                    what=journal_refusal.what,
                    why=journal_refusal.why,
                    how=journal_refusal.how,
                )
            case Refusal():
                return payload
        raise AssertionError(
            f"WHAT: no refusal is worded for the payload {payload!r}. WHY: the engine decided a refusal this edge does not "
            "word. HOW: word the payload in record_refusals.py."
        )

    def _next_how(self) -> str:
        return self._how.command("next", *self._how.run_args())

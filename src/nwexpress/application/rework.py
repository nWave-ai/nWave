"""The rework of a delivery in its own workspace: a reviewer's findings, the packet that freezes the candidate,
and the verdicts. A thin shell: read the journal and the review log under the workspace lock, decide with the pure
rules of domain/review.py, then append. The base recorded at init is never touched and no new workspace is made.
"""

from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.review.answer_commands import answer_command_lines, answer_command_words
from nwcore.review.answer_kind import AnswerKind
from nwcore.review.answer_mechanical import AnswerMechanical
from nwcore.review.answer_record import Answer
from nwcore.review.answer_stage import AnswerStage
from nwcore.review.case_observation import Observation
from nwcore.review.check_answer import check_answer
from nwcore.review.class_decision import ClassDecision
from nwcore.review.danger_floor import DangerFloor
from nwcore.review.derived_verdict import DerivedAccepted, DerivedIncomplete
from nwcore.review.floor_finding import FINDING_OWNERS, FloorFinding
from nwcore.review.held_verdict import HeldVerdict
from nwcore.review.outcome import Outcome
from nwcore.review.packet_admission import PacketRepeated, admit_packet
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.question_proof import QuestionProof
from nwcore.review.review_answer import ReviewAnswer
from nwcore.review.review_log import ReviewLog, packet_event
from nwcore.review.review_note import ReviewNote
from nwcore.review.review_observation import ReviewObservation
from nwcore.review.review_rounds import ReviewRounds
from nwcore.review.review_status import ReviewStatus, review_status
from nwcore.review.reviewer import Reviewer
from nwcore.review.verdict_admission import (
    VerdictRefused,
    VerdictRepeated,
    admit_verdict,
)
from nwcore.review.verdict_outcome import verdict_outcome
from nwcore.review.verdict_policy import VerdictPolicy
from nwexpress.application import release_commit_check, review_questions, slice_review
from nwexpress.application.refactor_verification import TRUNK_MOVED
from nwexpress.application.review_facts import review_facts
from nwexpress.application.review_standing import derive_standing, standing_accepts
from nwexpress.domain import review
from nwexpress.domain.class_decision import ClassDecisionRefusal
from nwexpress.domain.output_limits import OutputLimits
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.request_document import RequestDocument
from nwexpress.domain.review import Refused, Remedy
from nwexpress.domain.size_declaration_words import SIZE_HOW
from nwexpress.domain.trunk_moved import MalformedTrunkMoved, TrunkMoved
from nwexpress.domain.unreadable_candidate import Unreadable
from nwexpress.infrastructure import slice_state
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.candidate_reader import read_candidate
from nwexpress.infrastructure.frozen_snapshot import SnapshotRefused, frozen_folder
from nwexpress.infrastructure.request_files import RequestFile
from nwexpress.infrastructure.run_journal import run_journal


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.adapters.head_read import HeadRead
    from nwcore.mode import Mode
    from nwcore.review.derived_verdict import DerivedVerdict
    from nwcore.review.question_list import QuestionList
    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_packet import Packet
    from nwcore.review.review_verdict import Verdict
    from nwexpress.application.how_line import HowLine
    from nwexpress.application.review_log_port import ReviewLogPort
    from nwexpress.domain.observed_candidate import Observed
    from nwexpress.domain.root_toplevel import Toplevel
    from nwexpress.infrastructure.candidate_reader import CheckoutAnswers
    from nwexpress.infrastructure.command_runner import CommandRunner
    from nwexpress.infrastructure.workspace import Workspace

# nwexpress appends a second verdict for a candidate and the latest one holds; its output has always said so (owner rule O7).
VERDICT_POLICY = VerdictPolicy.LATEST_WINS


NO_KIND_OPTIONS = ("--kind", "<" + "|".join(kind.value for kind in AnswerKind) + ">")


@dataclass(frozen=True)
class Desk:
    """Where a rework happens: the workspace, the project root, the writer of repair lines, the home folder the cache resolves
    from, the top level admission read for the root, which the command's reads of that root reuse (t-1142), and the checkout
    reads of the command, which the packet's git reads share (t-1142, round 5)."""

    workspace: Workspace
    root: Path
    how: HowLine
    workflow: Mode
    home: Path
    review_log: ReviewLogPort
    toplevel: Toplevel | None = None
    reads: CheckoutAnswers | None = None
    head: HeadRead | None = None

    @property
    def located(self) -> tuple[str, str, str, str]:
        """The options that place a command on this workspace and this project."""
        return (
            "--feature",
            self.workspace.directory.name,
            "--repo-root",
            str(self.root),
        )

    def line(self, remedy: Remedy) -> str:
        if remedy is Remedy.SIZE:
            return SIZE_HOW
        if remedy is Remedy.STATUS:
            return self.how.command("status", *self.located[:2])
        if remedy is Remedy.PACKET:
            return self.how.command("packet", "--kind", "review", *self.located)
        return self.how.command(remedy.value, *self.located)

    def verdict_line(self, candidate: str) -> str:
        return self.how.command(
            "review",
            "close",
            *self.located,
            "--reviewer",
            "<reviewer id>",
            "--candidate",
            candidate,
        )

    def _tool_line(self, words: tuple[str, ...]) -> str:
        """The words of a review command (verb words, then the options) as this run's command line, with its own flags."""
        return self.how.command(*words[:3], *self.located, *words[3:])

    def answer_line(self, row, candidate: str, word: QuestionAnswer) -> str:
        """The command that records `word` for `row` on `candidate`, with this run's own flags."""
        return self._tool_line(answer_command_words(row, candidate, word))

    def answer_lines(self, rows: tuple, candidate: str) -> tuple[str, ...]:
        """The packet's answer commands: one yes line and one no line per printed row, and the not-judged line."""
        return answer_command_lines(rows, candidate, self._tool_line, NO_KIND_OPTIONS)

    def reviewer_scratch(self) -> str | None:
        """The scratch folder the request declares for the reviewer, or None when REQUEST.md declares none."""
        text = self.request_text()
        if text is None:
            return None
        return RequestDocument.declared_scratch(text)

    def request_text(self) -> str | None:
        """The text of REQUEST.md in the run's decision folder, or None when the request is not written yet."""
        request = RequestFile(self.workspace.decision_directory).path
        if not request.is_file():
            return None
        return request.read_text(encoding="utf-8")

    def refusal(self, refused: Refused, refusal_id: RefusalId) -> Refusal:
        return Refusal(
            refused.what,
            refused.why,
            self.line(refused.remedy),
            refusal_id=refusal_id,
        )


class RuleRefusal(Refusal):
    """A packet refusal that also states the commit rule the packet used; the CLI prints the rule on stdout first."""

    def __init__(
        self,
        what: str,
        why: str,
        how: str | None = None,
        *,
        refusal_id: RefusalId,
        rule: str | None,
    ) -> None:
        super().__init__(what, why, how, refusal_id=refusal_id)
        self.rule = rule


@dataclass(frozen=True)
class PacketReport:
    packet: Packet
    log: ReviewLog
    stale: tuple[str, ...]
    notes: tuple[str, ...]
    status: ReviewStatus
    rule: str | None = None


@dataclass(frozen=True)
class VerdictReport:
    verdict: Verdict
    repeated: bool
    notes: tuple[str, ...]
    derived: DerivedVerdict


def green_id(workflow: Mode) -> str | None:
    step = workflow.green_step()
    return None if step is None else step.id


def _latest_packet(log: ReviewLog) -> Packet:
    packet = log.latest_packet
    assert packet is not None, "a repeated packet names a candidate the log holds"
    return packet


def _latest_verdict(log: ReviewLog) -> Verdict:
    verdict = log.latest_verdict
    assert verdict is not None, "a repeated verdict names a verdict the log holds"
    return verdict


def _kept(desk: Desk, log: ReviewLog, event: Packet | Verdict) -> ReviewLog:
    """Append the event to the review file and return the log that holds it."""
    desk.review_log.append(desk.workspace, event)
    return ReviewLog((*log.events, event))


def require_review_kind(desk: Desk, kind: str) -> None:
    """Refuse a packet whose kind is not review, the only kind a packet has."""
    if kind != "review":
        raise desk.refusal(
            Refused(
                what=f"UnknownKind: {kind!r} is not review",
                why="a packet is the reviewer's packet of the review kind, and review is the only kind",
                remedy=Remedy.PACKET,
            ),
            RefusalId.PART_INVALID,
        )


MALFORMED_TRUNK_MOVED = (
    "craft's trunk_moved record is malformed (no unverified list): the taken-out tests cannot be read; "
    "record craft again on this candidate"
)


def read_log(review_log: ReviewLogPort, workspace: Workspace) -> ReviewLog:
    """The review log of the workspace; the caller holds the workspace lock while it decides on it."""
    return review_log.read(workspace)


def could_not_verify(desk: Desk) -> tuple[str, ...]:
    """The chosen tests craft took out of the required set and no replacement has verified yet, from the craft record."""
    with run_journal(desk.workspace).exclusive() as session:
        recorded = session.snapshot().latest_value("craft", TRUNK_MOVED)
    try:
        return TrunkMoved.from_record(recorded).unverified
    except MalformedTrunkMoved:
        return (MALFORMED_TRUNK_MOVED,)


def freeze_candidate(
    desk: Desk,
    per_slice: bool,
    decision: str | None = None,
    review_limit: tuple[int, str] | None = None,
) -> PacketReport:
    """Freeze the identity of the candidate for the reviewer; the same candidate frozen again writes nothing.

    A release-typed commit that changes only documents refuses the freeze before anything is written. When review_limit
    is given (the project requires a class decision) and the rejected rounds have reached it, a new candidate is frozen
    only with a class decision, which the packet then carries.
    """
    workflow = desk.workflow
    with run_journal(desk.workspace).exclusive() as session:
        journal = session.snapshot()
        log = desk.review_log.read(desk.workspace)
        observed = _candidate(desk)
        slice_review.require_reviewable_candidate(
            slice_review.slices_under_review(
                slice_state.read(desk.workspace), per_slice
            ),
            observed.identity.text,
        )
        extra_notes, rule = _release_commit_notes(desk)
        notes = (*observed.notes, *extra_notes)
        facts = review_facts(log, observed.identity)
        admitted = admit_packet(facts)
        if isinstance(admitted, PacketRepeated):
            packet, after = _latest_packet(log), log
        else:
            _require_class_decision(desk, log, decision, review_limit)
            packet = packet_event(
                log,
                journal,
                observed.identity,
                _now(),
                "" if decision is None else decision.strip(),
            )
            after = _kept(desk, log, packet)
        from nwcore.handoff import HandoffView

        return PacketReport(
            packet,
            after,
            HandoffView.fold(workflow, None, journal.records).stale(),
            notes,
            review_status(facts),
            rule,
        )


def _require_class_decision(
    desk: Desk,
    log: ReviewLog,
    decision: str | None,
    review_limit: tuple[int, str] | None,
) -> None:
    """At the review limit a new candidate needs a class decision; below it, or when none is required, nothing is asked."""
    if review_limit is None:
        return
    rounds = ReviewRounds.of(log.verdicts, *review_limit)
    if not rounds.at_limit:
        return
    problems = ClassDecision.problems(decision)
    if problems:
        example = desk.how.command(
            "packet",
            "--kind",
            "review",
            *desk.located,
            "--class-decision",
            "<the class of the finding that keeps returning, and what makes its next instance impossible by construction, or the decision to split the goal>",
        )
        raise ClassDecisionRefusal.refusal(rounds, problems, example)


def _release_commit_notes(desk: Desk) -> tuple[tuple[str, ...], str | None]:
    """Refuses a release-typed commit that changes only documents; returns the warnings and the rule used.

    The rule is None when the trunk is known. When the trunk is unknown the packet judges every commit from the base and
    returns the line that says so, which is not a warning. A refusal carries the same rule, so that the line is stated
    on stdout before the refusal; the refusal's own WHAT, WHY and HOW are unchanged.
    """
    baseline = BaselineStore(desk.workspace).read()
    if not baseline.is_available or baseline.sha is None:
        return (
            (
                "the commit types from the recorded base to HEAD were not checked: "
                f"no base is recorded ({baseline.reason}); run init in a clone that has a commit to record one",
            ),
            None,
        )
    try:
        lane = release_commit_check.read_commits(
            desk.root, baseline.sha, Path.home(), desk.reads
        )
    except GitDiffError as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the commits from the recorded base to HEAD cannot be read: {error}",
            why="a release-typed commit that changes only documents is found by reading these commits, and a candidate is not frozen while they are unread",
            how=desk.how.command("packet", "--kind", "review", *desk.located),
        ) from None
    rule = (
        None
        if lane.unknown_trunk is None
        else f"trunk unknown: judging every commit from the base ({lane.unknown_trunk})"
    )
    refused = release_commit_check.refusal(lane.commits, desk.root)
    if refused is not None:
        raise RuleRefusal(
            refused.what,
            refused.why,
            refused.how,
            refusal_id=RefusalId.POLICY_REFUSED,
            rule=rule,
        )
    return (), rule


def record_answer(
    desk: Desk,
    runner: CommandRunner,
    *,
    subject: str,
    question: str,
    answer: str,
    locator: str,
    expected: str,
    observed: str,
    red: str,
    reason: str,
    remediation: str,
    stage: str,
    mechanical: str,
    kind: str,
    size: str | None,
) -> Answer:
    """Record the answer to one printed question of the frozen candidate; every defect is refused in one pass."""
    if size is None:
        raise desk.refusal(_no_size(), RefusalId.STEP_REFUSED)
    lists = review_questions.lists_of_workspace(desk.workspace)
    production = review_questions.production_of(desk.workspace)
    printed = {
        row.id: row
        for row in review_questions.asked_rows(size, lists, production=production)
    }
    parsed = _answer_word(answer)
    stage_value, stage_defect = _attribution_word(AnswerStage, stage, "stage")
    mechanical_value, mechanical_defect = _attribution_word(
        AnswerMechanical, mechanical, "mechanical"
    )
    kind_value, kind_defect = (
        _attribution_word(AnswerKind, kind, "kind")
        if parsed is QuestionAnswer.NO
        else (None, None)
    )
    core = ReviewAnswer(
        question=question,
        answer=parsed,
        locator=locator or None,
        expected=expected or None,
        observed=observed or None,
        red=red or None,
        reason=reason or None,
        remediation=remediation or None,
        stage=stage_value,
        mechanical=mechanical_value,
    )
    with run_journal(desk.workspace).exclusive() as session:
        journal = session.snapshot()
        log = desk.review_log.read(desk.workspace)
        shared = check_answer(core, printed)
        subject_defects = _subject_defects(log, subject)
        defects = list(subject_defects)
        if parsed is None:
            defects.append(
                f"AnswerUnknown: {answer!r} is not yes, no or not-judged; give one of the three words"
            )
        defects += [
            text
            for text in (stage_defect, mechanical_defect, kind_defect)
            if text is not None
        ]
        defects += _kind_defects(parsed, kind_value, kind_defect)
        defects += [defect.what for defect in shared]
        defects += _red_defects(core, printed, runner, desk, subject)
        if defects:
            why = "an answer is checked before it is recorded; every defect of this one is listed, and none was recorded"
            if shared:
                why += ". " + " ".join(
                    f"{defect.what}: {defect.why} HOW: {defect.how}"
                    for defect in shared
                )
            row = printed.get(question)
            # A wrong subject has no command of its own to repeat: the packet prints the frozen candidate's lines.
            if row is None or subject_defects:
                raise desk.refusal(
                    Refused(
                        what="; ".join(defects),
                        why=why,
                        remedy=Remedy.PACKET,
                    ),
                    _refusal_id(defects),
                )
            raise _answer_refusal(
                "; ".join(defects),
                why,
                desk.answer_line(row, subject, parsed or QuestionAnswer.NO),
                _refusal_id(defects),
            )
        event = Answer(
            seq=log.next_seq,
            recorded_at=_now(),
            subject=subject,
            question=question,
            answer=answer,
            locator=locator,
            expected=expected,
            observed=observed,
            red=red,
            reason=reason,
            remediation=remediation,
            stage=stage,
            mechanical=mechanical,
            answer_kind=kind_value.value
            if kind_value is not None and parsed is QuestionAnswer.NO
            else "",
            journal_records=len(journal.records),
        )
        desk.review_log.append(desk.workspace, event)
        return event


def record_observation(desk: Desk, *, text: str) -> ReviewObservation:
    """Record one observation of the review; a danger-floor finding cites it by its id (R1, R2, ...)."""
    if not text.strip():
        raise desk.refusal(
            Refused(
                what="MissingFact: --text",
                why="an observation is the evidence a danger-floor finding cites; an observation with no text is no evidence",
                remedy=Remedy.PACKET,
            ),
            RefusalId.PART_INVALID,
        )
    with run_journal(desk.workspace).exclusive() as session:
        journal = session.snapshot()
        log = desk.review_log.read(desk.workspace)
        event = ReviewObservation(
            seq=log.next_seq,
            recorded_at=_now(),
            id=f"R{len(log.observations) + 1}",
            text=text,
            journal_records=len(journal.records),
        )
        desk.review_log.append(desk.workspace, event)
        return event


def record_note(
    desk: Desk,
    *,
    subject: str,
    what: str,
    why: str,
    how: str,
    locator: str,
) -> ReviewNote:
    """Record a note on the frozen candidate: a defect outside the questions, which never blocks a verdict."""
    parts = {"--what": what, "--why": why, "--how": how, "--locator": locator}
    with run_journal(desk.workspace).exclusive() as session:
        journal = session.snapshot()
        log = desk.review_log.read(desk.workspace)
        blank = [flag for flag, value in parts.items() if not value.strip()]
        defects = _subject_defects(log, subject) + [
            f"MissingFact: {flag}" for flag in blank
        ]
        if defects:
            raise desk.refusal(
                Refused(
                    what="; ".join(defects),
                    why="a note names what is wrong, why it matters, how to fix it and where it is; a blank part leaves it unfit to read",
                    remedy=Remedy.PACKET,
                ),
                _refusal_id(defects),
            )
        event = ReviewNote(
            seq=log.next_seq,
            recorded_at=_now(),
            subject=subject,
            what=what,
            why=why,
            how=how,
            locator=locator,
            journal_records=len(journal.records),
        )
        desk.review_log.append(desk.workspace, event)
        return event


def record_finding(
    desk: Desk,
    *,
    subject: str,
    floor: str,
    observation: str,
    owner: str,
    what: str,
    why: str,
    how: str,
    locator: str,
) -> FloorFinding:
    """Record a danger-floor finding on the frozen candidate: it blocks the verdict and cites a recorded observation."""
    with run_journal(desk.workspace).exclusive() as session:
        journal = session.snapshot()
        log = desk.review_log.read(desk.workspace)
        defects = _subject_defects(log, subject)
        if floor not in {member.value for member in DangerFloor}:
            defects.append(f"UnknownFloor: {floor}")
        if owner not in FINDING_OWNERS:
            defects.append(f"UnknownOwner: {owner}")
        if not observation.strip():
            defects.append("MissingFact: --observation")
        elif observation not in {item.id for item in log.observations}:
            defects.append(f"UnknownObservation: {observation}")
        for flag, value in (
            ("--what", what),
            ("--why", why),
            ("--how", how),
            ("--locator", locator),
        ):
            if not value.strip():
                defects.append(f"MissingFact: {flag}")
        if defects:
            raise desk.refusal(
                Refused(
                    what="; ".join(defects),
                    why="a danger-floor finding blocks only on a floor class and cites an observation the review recorded; every defect is listed and nothing was written",
                    remedy=Remedy.PACKET,
                ),
                _refusal_id(defects),
            )
        numbered = sum(1 for event in log.events if isinstance(event, FloorFinding))
        event = FloorFinding(
            seq=log.next_seq,
            recorded_at=_now(),
            subject=subject,
            id=f"F{numbered + 1}",
            floor=floor,
            observation=observation,
            owner=owner,
            what=what,
            why=why,
            how=how,
            locator=locator,
            journal_records=len(journal.records),
        )
        desk.review_log.append(desk.workspace, event)
        return event


def _subject_defects(log: ReviewLog, subject: str) -> list[str]:
    """The defects of a record's subject, to be named with the record's other defects: blank, or not the frozen candidate."""
    if not subject.strip():
        return ["MissingFact: --subject"]
    frozen = log.latest_packet
    if frozen is None or frozen.candidate != subject:
        return [f"the candidate {subject} is not the one the packet froze"]
    return []


def _answer_refusal(what: str, why: str, how: str, refusal_id: RefusalId) -> Refusal:
    """The refusal of an answer whose row is printed: its HOW is the row's own filled command."""
    return Refusal(what, why, how, refusal_id=refusal_id)


def _refusal_id(defects: list[str]) -> RefusalId:
    """A record refused only because its candidate is not the frozen one is a step refusal; any other defect makes it a part refusal."""
    if defects and all(defect.startswith("the candidate ") for defect in defects):
        return RefusalId.STEP_REFUSED
    return RefusalId.PART_INVALID


def _red_defects(
    answer: ReviewAnswer,
    printed: Mapping[str, QuestionRow],
    runner: CommandRunner,
    desk: Desk,
    subject: str,
) -> list[str]:
    """A case answer's red command runs now, only on the frozen candidate, and must fail on it; a run that passes, cannot
    start, or finds the candidate changed before or after it is refused."""
    row = printed.get(answer.question)
    if row is None or row.proof is not QuestionProof.CASE or not answer.red:
        return []
    if answer.answer is not QuestionAnswer.NO:
        return []
    if _candidate(desk).identity.text != subject:
        return [
            f"CandidateChanged: {answer.question}: the candidate on disk is not {subject}, so the red command {answer.red!r} was not run; it runs only on the candidate the packet froze"
        ]
    try:
        with frozen_folder(subject, desk.root, desk.home, desk.toplevel) as folder:
            outcome = runner.run(shlex.split(answer.red), folder)
    except SnapshotRefused as refused:
        return [
            f"RedNotRun: {answer.question}: {refused.what}. WHY: {refused.why}. HOW: {refused.how}; so the red command {answer.red!r} was not run"
        ]
    except (OSError, subprocess.SubprocessError) as error:
        return [
            f"RedNotRun: {answer.question}: the frozen candidate {subject} could not be run ({error}), so the red command {answer.red!r} was not run"
        ]
    run = Observation(outcome.as_value(OutputLimits.SLOWEST_KEPT), outcome.problem)
    if run.passed or run.problem is not None:
        return [
            f"RedPasses: {answer.question}: the red command {answer.red!r} did not fail on the candidate ({run.describe()}); a case must fail on the candidate to prove a no"
        ]
    return []


def _core(answer: Answer) -> ReviewAnswer:
    return ReviewAnswer(
        question=answer.question,
        answer=QuestionAnswer(answer.answer),
        locator=answer.locator or None,
        expected=answer.expected or None,
        observed=answer.observed or None,
        red=answer.red or None,
        reason=answer.reason or None,
        remediation=answer.remediation or None,
        stage=AnswerStage(answer.stage) if answer.stage else None,
        mechanical=AnswerMechanical(answer.mechanical) if answer.mechanical else None,
        kind=answer.answer_kind or None,
    )


def _answer_word(text: str) -> QuestionAnswer | None:
    """The answer a word names, or None when it is not yes, no or not-judged: the shared check then names it."""
    try:
        return QuestionAnswer(text)
    except ValueError:
        return None


def _attribution_word(
    kind: type[StrEnum], text: str, flag: str
) -> tuple[StrEnum | None, str | None]:
    """The value a stage or mechanical word names, or (None, the defect) when the word is not one the enum defines."""
    if not text:
        return None, None
    try:
        return kind(text), None
    except ValueError:
        words = ", ".join(member.value for member in kind)
        return None, (
            f"AttributionUnknown: --{flag} {text!r} is not one of {words}; give one of those words or leave the flag out"
        )


def _kind_defects(
    answer: QuestionAnswer | None,
    kind: StrEnum | None,
    defect: str | None,
) -> list[str]:
    """A no answer carries one kind of the closed set; a word the set does not hold is reported by its own defect, not twice.
    A kind named on another answer is not read, so it is not refused."""
    if answer is QuestionAnswer.NO and kind is None and defect is None:
        return [
            "KindMissing: a no answer carries no kind; give --kind with behaviour, process-with-effect or form-report"
        ]
    return []


def _no_size() -> Refused:
    return Refused(
        what="no work size is recorded: the questions are the ones the recorded size asks",
        why="without a size nothing says which questions to answer, so no question is asked and nothing is accepted",
        remedy=Remedy.SIZE,
    )


def derives_accepted(
    log: ReviewLog,
    size: str | None,
    lists: tuple[QuestionList, ...],
    *,
    production: bool | None,
) -> bool:
    """Whether the answers and danger-floor findings recorded now derive an accepted review of the latest packet's candidate.

    A recorded accepted close is not enough: a later no, a not-judged, or a floor finding can change what the same
    inputs derive. Without a size or a packet nothing is derived, so nothing holds. The lists are the delivery's own, and
    production says whether the change holds a production file (None when it cannot be read).
    """
    frozen = log.latest_packet
    if frozen is None:
        return False
    candidate = frozen.candidate
    return standing_accepts(
        size,
        {
            question: _core(answer)
            for question, answer in log.answers_for(candidate).items()
        },
        tuple(finding.id for finding in log.findings_for(candidate)),
        lists,
        production=production,
    )


def open_form_fixes(
    log: ReviewLog,
    size: str | None,
    lists: tuple[QuestionList, ...],
    *,
    production: bool | None,
) -> tuple[ReviewAnswer, ...]:
    """The form findings the accepted review of the latest packet's candidate names: the binding rows answered no with the
    kind form-report. They block nothing; each is a place to fix, and the fix is checked narrowly by the review gate.
    Without a size, a packet, or an accepted derivation there are none."""
    frozen = log.latest_packet
    if frozen is None or size is None:
        return ()
    candidate = frozen.candidate
    derived = derive_standing(
        size,
        {
            question: _core(answer)
            for question, answer in log.answers_for(candidate).items()
        },
        tuple(finding.id for finding in log.findings_for(candidate)),
        lists,
        production=production,
    )
    return derived.form_fixes if isinstance(derived, DerivedAccepted) else ()


def record_verdict(
    desk: Desk, reviewer: str, named: str, size: str | None
) -> VerdictReport:
    """Derive the verdict of the frozen candidate from its answers and record it; a verdict that names another candidate is refused."""
    draft = review.verdict_draft(reviewer, named)
    no_size = _no_size() if size is None else None
    if isinstance(draft, Refused) or no_size is not None:
        problems = [draft] if isinstance(draft, Refused) else []
        if no_size is not None:
            problems.append(no_size)
        raise desk.refusal(
            Refused(
                what="; ".join(problem.what for problem in problems),
                why="a verdict names its reviewer, the candidate judged and the size whose questions it derives; every defect is listed and nothing was written",
                remedy=Remedy.SIZE if no_size is not None else Remedy.PACKET,
            ),
            RefusalId.PART_INVALID,
        )
    with run_journal(desk.workspace).exclusive() as session:
        journal = session.snapshot()
        log = desk.review_log.read(desk.workspace)
        observed = _candidate(desk)
        answers = {
            question: _core(answer)
            for question, answer in log.answers_for(draft.candidate.text).items()
        }
        floors = tuple(finding.id for finding in log.findings_for(draft.candidate.text))
        derived = derive_standing(
            size,
            answers,
            floors,
            review_questions.lists_of_workspace(desk.workspace),
            production=review_questions.production_of(desk.workspace),
        )
        if isinstance(derived, DerivedIncomplete):
            # The candidate is admitted first: a verdict for a candidate no packet froze is refused as such, not as incomplete.
            provisional = admit_verdict(
                review_facts(log, observed.identity),
                HeldVerdict(
                    candidate=draft.candidate,
                    outcome=Outcome.ACCEPTED,
                    reviewer=Reviewer(draft.reviewer),
                ),
                VERDICT_POLICY,
            )
            if isinstance(provisional, VerdictRefused):
                latest = log.latest_packet
                frozen_text = None if latest is None else latest.candidate
                raise desk.refusal(
                    review.verdict_refusal(provisional, frozen_text),
                    RefusalId.STEP_REFUSED,
                )
            raise desk.refusal(
                Refused(
                    what=f"the review is incomplete: unanswered {', '.join(derived.missing) or 'none'}",
                    why="a verdict is derived from every binding question the size asks; a question with no answer keeps the review open, and nothing is chosen for it; a not-judged answer with its reason keeps nothing open and is recorded as unverified",
                    remedy=Remedy.PACKET,
                ),
                RefusalId.STEP_REFUSED,
            )
        outcome = verdict_outcome(derived)
        verdict = HeldVerdict(
            candidate=draft.candidate,
            outcome=outcome,
            reviewer=Reviewer(draft.reviewer),
        )
        decision = admit_verdict(
            review_facts(log, observed.identity),
            verdict,
            VERDICT_POLICY,
        )
        if isinstance(decision, VerdictRefused):
            latest = log.latest_packet
            frozen_text = None if latest is None else latest.candidate
            raise desk.refusal(
                review.verdict_refusal(decision, frozen_text), RefusalId.STEP_REFUSED
            )
        if isinstance(decision, VerdictRepeated):
            return VerdictReport(_latest_verdict(log), True, observed.notes, derived)
        event = review.verdict_event(
            log, journal, replace(draft, outcome=outcome.value), _now()
        )
        desk.review_log.append(desk.workspace, event)
        return VerdictReport(event, False, observed.notes, derived)


def _candidate(desk: Desk) -> Observed:
    observed = read_candidate(desk.root, desk.toplevel, desk.head)
    if isinstance(observed, Unreadable):
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the candidate cannot be read: {observed.reason}",
            why="a packet and a verdict name the candidate by its identity, which is read from the project directory",
            how=desk.how.command(
                "packet", "--kind", "review", *desk.located[:3], "<project directory>"
            ),
        )
    return observed


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")

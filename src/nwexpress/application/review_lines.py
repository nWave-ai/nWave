"""The lines the review adds to what the tool prints: the stale line, the status lines, the reviewer's packet and
the review section of the summary. Pure: every line is derived from the log and the values given.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.answer_kind import AnswerKind
from nwcore.review.measured_finding import MeasuredFinding
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.review_log import ReviewLog, verdict_for
from nwcore.review.review_metrics import ReviewMetrics
from nwcore.review.review_rounds import ReviewRounds
from nwcore.review.review_status import Holds


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.review.answer_record import Answer
    from nwcore.review.review_packet import Packet
    from nwcore.review.review_status import ReviewStatus

UPSTREAM_CAUSE = "an earlier step was recorded again after them; record them again or say why they still hold"
VERDICT_STEP_NOTE = "a verdict holds only for the candidate it judged: record it again for this candidate"


def stale_line(stale: tuple[str, ...]) -> str | None:
    """The one line that names the stale steps, with the cause the reader can act on."""
    if not stale:
        return None
    return f"stale ({UPSTREAM_CAUSE}): {', '.join(stale)}"


def verdict_line(log: ReviewLog, derives_accepted: bool) -> str:
    """The latest verdict, with what has happened to the candidate since: nothing is said to hold beyond its identity.

    An accepted verdict the current answers and floors no longer derive is superseded, not held.
    """
    verdict = log.latest_verdict
    if verdict is None:
        return "verdict: none recorded"
    frozen = log.latest_packet
    if (
        verdict.outcome == "accepted"
        and not derives_accepted
        and frozen is not None
        and frozen.candidate == verdict.candidate
    ):
        return (
            f"verdict: superseded: {verdict.describe()} no longer holds; the current answers and danger-floor findings "
            f"do not derive an accepted review of {verdict.candidate}"
        )
    line = f"verdict: {verdict.describe()}"
    if frozen is not None and frozen.candidate != verdict.candidate:
        return f"{line}; {frozen.candidate} was frozen after it and has no verdict"
    return line


def unverified_lines(log: ReviewLog) -> tuple[str, ...]:
    """The rows the latest frozen candidate has answered not-judged, with their reasons: the evidence the route requires was
    absent. They block nothing and are never a yes; every reader of the review (status, packet, summary) lists them, so an
    accepted verdict is never read as a complete one (ADR-CORE-004 Amendment 6). Derived from the log, nothing stored twice."""
    frozen = log.latest_packet
    if frozen is None:
        return ()
    return tuple(
        f"unverified: {question} (not-judged: {answer.reason or 'no reason recorded'}); it blocks nothing and is not a yes"
        for question, answer in log.answers_for(frozen.candidate).items()
        if answer.answer == "not-judged"
    )


def status_lines(log: ReviewLog, derives_accepted: bool) -> tuple[str, ...]:
    """Nothing for a workspace without review records, so its status reads as it always did."""
    if not log.events:
        return ()
    lines: list[str] = []
    frozen = log.latest_packet
    if frozen is not None:
        lines.append(f"candidate: {frozen.candidate} frozen for review")
    if log.verdicts:
        lines.append(verdict_line(log, derives_accepted))
    lines.extend(unverified_lines(log))
    return tuple(lines)


def packet_lines(  # noqa: PLR0913 - one line per fact the reviewer needs; each fact is an argument
    packet: Packet,
    log: ReviewLog,
    *,
    root: str,
    workspace: str,
    base: str,
    size_line: str,
    stale: tuple[str, ...],
    verdict_command: str,
    reviewer_scratch: str | None,
    status: ReviewStatus,
    questions: tuple[str, ...],
    derives_accepted: bool,
    could_not_verify: tuple[str, ...] = (),
    answer_commands: tuple[str, ...] = (),
    difference: tuple[str, ...] = (),
    declared: tuple[str, ...] = (),
) -> tuple[str, ...]:
    holding = (
        verdict_for(log, packet.candidate)
        if isinstance(status, Holds) and derives_accepted
        else None
    )
    earlier = [
        verdict for verdict in log.verdicts if verdict.candidate != packet.candidate
    ]
    lines = [
        "REVIEW PACKET",
        f"candidate: {packet.candidate}",
        f"root: {root}",
        f"workspace: {workspace}",
        f"base: {base}",
        size_line,
        *(
            [
                f"could-not-verify: {len(could_not_verify)} chosen test(s) not verified on the candidate: "
                f"{', '.join(could_not_verify)}; the trunk took them out, and no named replacement has passed on "
                "the candidate and on the trunk tip, so this candidate is not complete"
            ]
            if could_not_verify
            else []
        ),
    ]
    lines.extend(difference)
    lines.extend(declared)
    if packet.decision:
        lines.append(f"class decision: {packet.decision}")
    if stale:
        lines.append(f"stale steps: {', '.join(stale)}")
    lines.append(
        "verdict: none recorded for this candidate"
        if holding is None
        else f"verdict: {holding.outcome} by {holding.reviewer} (recorded {holding.recorded_at})"
    )
    lines.extend(unverified_lines(log))
    if earlier:
        lines.append(
            f"earlier verdict: {earlier[-1].describe()}; it does not hold for this candidate"
        )
    lines += [
        "A verdict holds only for this candidate identity. If the candidate changes, run packet again and review the new candidate.",
        *questions,
        *(
            [
                "How to answer: run the line of the row with your answer; replace each <placeholder> with real text. "
                "A no needs expected, observed and one kind (a case row also a red command that fails on the candidate); "
                "a refused answer prints its row's line again. Then close once with the verdict command.",
                *answer_commands,
            ]
            if answer_commands
            else []
        ),
        f"record the verdict with: {verdict_command}",
        reviewer_scratch_line(reviewer_scratch),
    ]
    return tuple(lines)


def reviewer_scratch_line(reviewer_scratch: str | None) -> str:
    """The reviewer's scratch folder as the request declares it, with how long it lives; or that none is declared."""
    if reviewer_scratch is None:
        return (
            "reviewer scratch: none declared; REQUEST.md names no declared scratch folder, so write the request again "
            "with nwexpress request --force to declare one. The executor writes in its own lane's .scratch folder."
        )
    return (
        f"reviewer scratch: {reviewer_scratch}; the reviewer writes scratch only there. It dies with the workspace when "
        "it is the workspace's .scratch folder; a folder the owner gave is kept by its owner. The executor writes in its "
        "own lane's .scratch folder, not here. Evidence the review needs goes into the lane's evidence folder as a "
        "source file, a receipt or a verdict; a binary, cache, export or tree copy is never evidence."
    )


def summary_lines(log: ReviewLog, derives_accepted: bool) -> list[str]:
    """The review section of the summary brief; empty when the workspace holds no review record. An accepted verdict of the
    latest packet that the current answers and floors no longer derive is superseded, never held."""
    if not log.events:
        return []
    lines = ["## Review", ""]
    lines += [
        f"- candidate frozen: {packet.candidate} (recorded {packet.recorded_at})"
        for packet in log.packets
    ]
    frozen = log.latest_packet
    for verdict in log.verdicts:
        if (
            verdict is log.latest_verdict
            and verdict.outcome == "accepted"
            and not derives_accepted
            and frozen is not None
            and frozen.candidate == verdict.candidate
        ):
            lines.append(
                f"- verdict: superseded: {verdict.describe()} no longer holds; the current answers and danger-floor findings "
                f"do not derive an accepted review of {verdict.candidate}"
            )
        else:
            lines.append(
                f"- verdict: {verdict.describe()} (recorded {verdict.recorded_at}); it holds for that identity only"
            )
    return [*lines, *(f"- {line}" for line in unverified_lines(log)), ""]


def measured_findings(log: ReviewLog) -> list[MeasuredFinding]:
    """The findings the round lines count. Each close counts the no answers and danger-floor findings of its candidate as
    they stood when the close was recorded, so a later answer changes no earlier round. A value the answer does not declare
    reads not-recorded; nothing is defaulted to review."""
    findings: list[MeasuredFinding] = []
    for verdict in log.verdicts:
        recorded = ReviewLog(
            tuple(event for event in log.events if event.seq < verdict.seq)
        )
        for answer in recorded.answers_for(verdict.candidate).values():
            if QuestionAnswer(answer.answer) is QuestionAnswer.NO:
                findings.append(
                    MeasuredFinding(
                        mechanical=answer.mechanical or "",
                        stage=answer.stage or "",
                    )
                )
        findings.extend(
            MeasuredFinding() for _ in recorded.findings_for(verdict.candidate)
        )
    return findings


def round_line(log: ReviewLog, limit: int, source: str) -> str:
    """The review round line with the measurement of this log: one definition shared with nwdes, read from the log alone."""
    metrics = ReviewMetrics.of(log.verdicts, measured_findings(log))
    return ReviewRounds.of(log.verdicts, limit, source).line(metrics)


NOT_RECORDED = "not recorded"


def no_kind_lines(answers: Mapping[str, Answer]) -> tuple[str, ...]:
    """One line per kind the no answers of a candidate carry, naming each row; a no stored without a kind counts as not recorded."""
    nos = {
        question: answer
        for question, answer in answers.items()
        if answer.answer == QuestionAnswer.NO
    }
    kinds = (*(kind.value for kind in AnswerKind), NOT_RECORDED)
    return tuple(
        f"no by kind: {kind}: {', '.join(rows)}"
        for kind in kinds
        if (
            rows := [
                q for q, a in nos.items() if (a.answer_kind or NOT_RECORDED) == kind
            ]
        )
    )

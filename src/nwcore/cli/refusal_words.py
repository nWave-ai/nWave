"""The words of every refusal the verbs print: one renderer, so each engine payload or defect becomes WHAT, WHY and HOW from its
own fields. The HOW is a command line built from the engine's invocation, so it keeps the supplied bytes. A judge refusal is
rendered from its findings: each judge's finding, the judge's reason, and how to change the subject or remove the judge."""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING

from nwcore.admission import Submission
from nwcore.admission.defect_kind import DefectKind
from nwcore.cli.value_refusal import ValueRefusal
from nwcore.domain.journal.journal_changed import JournalChanged
from nwcore.domain.journal.journal_not_confirmed import JournalNotConfirmed
from nwcore.domain.journal.journal_not_written import JournalNotWritten
from nwcore.domain.journal.journal_unreadable import JournalUnreadable
from nwcore.engine.awaiting_answer import AwaitingAnswer
from nwcore.engine.blocked_step import BlockedStep
from nwcore.engine.inadmissible_record import InadmissibleRecord
from nwcore.engine.judged_refusal import JudgedRefusal
from nwcore.engine.judges_not_verified import JudgesNotVerified
from nwcore.engine.malformed_submission import MalformedSubmission
from nwcore.engine.repeated_step import RepeatedStep
from nwcore.engine.replay_does_not_settle import ReplayDoesNotSettle
from nwcore.engine.replay_refused import ReplayRefused
from nwcore.engine.unknown_step import UnknownStep
from nwcore.params import params
from nwcore.params.field_placeholder import placeholder_of
from nwcore.result.outcome import Built


JUDGE_REFUSAL_EXIT = 2
"""The exit code of a record refused by a judge. The request requires the same code as the nwexpress record path, which exits 2
for every refusal it raises (acceptance 1: the same text, order and exit code). The refusals of the other kinds keep the code
this entry has always given them: 1."""


def exit_code_of(payload: object) -> int:
    """The exit code of a refusal of a record or a replay, given its engine payload."""
    inner = payload.payload if isinstance(payload, ReplayRefused) else payload
    return JUDGE_REFUSAL_EXIT if isinstance(inner, JudgedRefusal) else 1


def refusal_id_of(payload: object) -> str | None:
    """The id the WHAT line of a refusal names, when the refusal is a judge's: the same id the nwexpress record path prints
    (CheckFailed), so both entries word a judge refusal alike. Other payloads name no id on the generic entry."""
    return (
        "CheckFailed"
        if isinstance(payload, (JudgedRefusal, JudgesNotVerified))
        else None
    )


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from nwcore.admission.field_defect import FieldDefect
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.mode import Mode


def words(  # noqa: PLR0913, PLR0917 - a refusal reads the payload, the mode, the step, the submission, the workspace and the program
    payload: object,
    mode: Mode,
    step_id: str,
    submission: Submission,
    workspace: str,
    program: Sequence[str],
) -> tuple[str, str, str]:
    match payload:
        case UnknownStep(step_id=unknown):
            return (
                f"the mode declares no step '{unknown}'",
                "a record names one of the steps the workflow declares",
                f"use one of: {', '.join(mode.ids)}",
            )
        case MalformedSubmission(step_id=named, what=what, help=help_text):
            return (
                f"the record of '{named}' is malformed: {what}",
                f"a record names each parameter as --NAME VALUE, with one value; {help_text}",
                how(mode, named, submission, workspace, {}, program),
            )
        case InadmissibleRecord(refusal=refusal):
            return defect_words(
                refusal.first, mode, step_id, submission, workspace, program
            )
        case ValueRefusal(defect=defect):
            placeholders = {defect.origin: placeholder(mode, step_id, defect.origin)}
            return (
                defect.what,
                defect.why,
                how(mode, step_id, submission, workspace, placeholders, program),
            )
        case JudgedRefusal(found=found):
            return judged_words(found)
        case JudgesNotVerified(step_id=unverified, missing=missing):
            return (
                f"step '{unverified}' cannot be verified: its judge '{missing[0]}' has no function in the judges module",
                "a judged step is recorded only when every judge it declares runs, and a record that skipped one would be accepted without its check",
                f"add a function named '{missing[0]}' to the judges module, or remove the [[check]] row that names it, then record the step again",
            )
        case JournalUnreadable(path=path, reason=reason):
            return (
                f"the journal '{path}' cannot be read: {reason}",
                "the journal is the history that decides the next step and the counts, and a record is written only after it is read",
                shlex.join([*program, "next", "--workspace", workspace]),
            )
        case JournalChanged(path=path, expected=expected, found=found):
            return (
                f"the journal '{path}' changed since it was read: the record was decided on the journal content with digest {expected}, the file holds digest {found}",
                "the reader and the writer must describe the same journal bytes, and an append on a journal other than the one the record was decided on would write a record that does not follow from its history, so nothing is written",
                shlex.join([*program, "next", "--workspace", workspace]),
            )
        case JournalNotConfirmed(step=step, written=written, found=found):
            return (
                f"the write of step '{step}' is not confirmed by the journal read: the record written ({written}) is not the last entry the journal read gives, which ends with {found}",
                "the reader and the writer describe different stores, so the record cannot be trusted to be in the journal, and nothing more is appended",
                f"give the tool a reader and a writer of the same journal file, then run: {shlex.join([*program, 'next', '--workspace', workspace])}",
            )
        case JournalNotWritten(what=text, why=reason, how=advice):
            return text, reason, advice
        case BlockedStep(step_id=blocked, unmet=unmet):
            need = unmet[0]
            return (
                f"step '{blocked}' cannot be recorded: it needs '{need}', which is not recorded yet",
                "a step is recorded from the steps it needs, and the journal holds none of them yet",
                how(mode, need, Submission(), workspace, {}, program),
            )
        case RepeatedStep(step_id=repeated, revision=revision):
            return (
                f"step '{repeated}' is already recorded at revision {revision} and does not repeat",
                "a step that does not repeat takes one record",
                shlex.join([*program, "next", "--workspace", workspace]),
            )
        case AwaitingAnswer(step_id=awaited, after_step=after):
            return (
                f"step '{awaited}' waits for an answer to '{after}'",
                "the mode pauses after that step, and the person answers the pause first",
                shlex.join([*program, "next", "--workspace", workspace]),
            )
        case _:
            return (
                f"the engine refused the record of '{step_id}': {type(payload).__name__}",
                "a precondition of the engine holds for this record, and the record is not written",
                shlex.join([*program, "next", "--workspace", workspace]),
            )


def judged_words(
    found: tuple[tuple[object, object], ...],
) -> tuple[str, str, str]:
    """The WHAT, WHY and HOW of a record a judge refused: every finding in check order, each with its judge's reason and removal
    condition. The finding's kind, subject and details are shown as the judge returned them."""
    return (
        "; ".join(
            f"judge '{decl.id}' found {finding.kind} in {finding.subject}"  # type: ignore[attr-defined]
            for decl, finding in found
        ),
        "; ".join(
            f"{finding.details}; judge '{decl.id}' is kept because {decl.reason}"  # type: ignore[attr-defined]
            for decl, finding in found
        ),
        "; ".join(
            f"change {finding.subject} so that judge '{decl.id}' finds no {finding.kind}, "  # type: ignore[attr-defined]
            f"or remove the judge when {decl.remove_when}"  # type: ignore[attr-defined]
            for decl, finding in found
        ),
    )


def replay_words(
    payload: object, mode: Mode, workspace: str, program: Sequence[str]
) -> tuple[str, str, str]:
    match payload:
        case ReplayRefused(step_id=failed, submission=kept, payload=inner):
            what, why, how_text = words(inner, mode, failed, kept, workspace, program)
            return f"replay stopped at step '{failed}': {what}", why, how_text
        case ReplayDoesNotSettle():
            return (
                "the replay does not settle: the stale steps keep changing",
                "the replay re-records each stale step once per pass, and a bounded number of passes is spent",
                shlex.join([*program, "next", "--workspace", workspace]),
            )
        case _:
            return words(payload, mode, "", Submission(), workspace, program)


def defect_words(  # noqa: PLR0913, PLR0917 - a defect reads the same six parts as words, each one a caller decision
    defect: FieldDefect,
    mode: Mode,
    step_id: str,
    submission: Submission,
    workspace: str,
    program: Sequence[str],
) -> tuple[str, str, str]:
    name = defect.origin
    step = mode.find(step_id)
    names = ", ".join(field.name for field in step.fields) if step is not None else ""
    if defect.kind is DefectKind.UNKNOWN_NAME:
        return (
            f"parameter '{name}' is not declared by step '{step_id}'",
            f"step '{step_id}' takes only the parameters its template declares by tags: {names}",
            how(mode, step_id, submission, workspace, {}, program),
        )
    declared = declared_field(mode, step_id, name)
    tag = tag_why(mode, step_id, name, declared)
    if defect.kind is DefectKind.MISSING:
        return (
            f"required parameter '{name}' is missing",
            tag,
            how(
                mode,
                step_id,
                submission,
                workspace,
                {name: placeholder(mode, step_id, name)},
                program,
            ),
        )
    if defect.kind is DefectKind.DUPLICATE:
        return (
            f"parameter '{name}' is given twice",
            f"a required parameter takes one value, and two values would not say which one the handoff keeps; {tag}",
            how(mode, step_id, submission, workspace, {}, program),
        )
    return (
        f"parameter '{name}' does not take the number of values it was given",
        tag,
        how(mode, step_id, submission, workspace, {}, program),
    )


def tag_why(mode: Mode, step_id: str, name: str, declared: FieldSpec | None) -> str:
    template = mode.api.form_of(step_id).template or "the workflow"
    meaning = declared.help if declared is not None else "no meaning is declared"
    return f"parameter '{name}' is declared by a tag of template '{template}' ({meaning}); a record gives it one value"


def declared_field(mode: Mode, step_id: str, name: str) -> FieldSpec | None:
    step = mode.find(step_id)
    if step is None:
        return None
    return next((field for field in step.fields if field.name == name), None)


def placeholder(mode: Mode, step_id: str, name: str) -> str:
    declared = declared_field(mode, step_id, name)
    return (
        placeholder_of(declared, mode.kind_of(step_id, name))
        if declared is not None
        else "<value>"
    )


def how(  # noqa: PLR0913, PLR0917 - the corrected command reads the six parts of the engine's invocation, each a caller decision
    mode: Mode,
    step_id: str,
    submission: Submission,
    workspace: str,
    placeholders: Mapping[str, str],
    program: Sequence[str],
) -> str:
    """The corrected record command as a shell line, from the engine's invocation: the program, the verb, the step, the
    workspace, then each option with its value. A value named in placeholders is replaced by its placeholder."""
    projected = params(mode, step_id, None)
    if not isinstance(projected, Built):
        return shlex.join([*program, "next", "--workspace", workspace])
    options = shlex.split(projected.value.how(submission))[1:]
    fixed: list[str] = []
    for index in range(0, len(options), 2):
        name = options[index][2:]
        fixed += [options[index], placeholders.get(name, options[index + 1])]
    return shlex.join([*program, "record", step_id, "--workspace", workspace, *fixed])

"""One typed input of a step: what it accepts, what it refuses and how it is shown.

A wrapper over the engine's FieldSpec. nwcore.mode checked the declaration; the generic kinds (text, choice, integer,
command line, identifiers, evidence characters) are nwcore.kinds, pure functions that return a value or a FieldRefusal.
This class keeps the nwexpress families and renders every refusal with the words it has always had.
"""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.checks import (
    CommandVerdict,
    CommandVerdictKind,
    command_facts,
    judge_outcome,
)
from nwcore.kinds.boolean_value import accept_boolean
from nwcore.kinds.choice_value import accept_choice
from nwcore.kinds.command_line_value import accept_command_line
from nwcore.kinds.evidence_length import accept_evidence
from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.identifier_coverage import coverage_refusal, missing_identifiers
from nwcore.kinds.integer_value import accept_integer
from nwcore.kinds.prefixed_item import PrefixedItem
from nwcore.kinds.refusal_reason import RefusalReason
from nwcore.kinds.text_value import accept_text
from nwcore.mode import FieldKind, FieldSpec
from nwcore.review.question_answer import QuestionAnswer
from nwexpress.domain.case_spec import CaseSpec
from nwexpress.domain.declared_path import DeclaredPath
from nwexpress.domain.fault import Fault
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.message_item import MessageItem
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.review_item import ReviewItem
from nwexpress.domain.scenario import Scenario
from nwexpress.domain.scenario_repair import ScenarioRepair
from nwexpress.domain.self_review_item import parse_item
from nwexpress.domain.self_review_verdict import SelfReviewVerdict
from nwexpress.domain.typesafe_outcome import TypesafeOutcome


if TYPE_CHECKING:
    from collections.abc import Sequence
    from nwcore.review.question_row import QuestionRow
    from nwcore.review.review_answer import ReviewAnswer
    from nwcore.command.command_outcome import CommandOutcome
    from nwcore.domain.rigor.command_bound_limit import CommandBoundLimit
    from nwcore.kinds.shell_operator import ShellOperator
    from nwexpress.domain.case_result import CaseResult


class Field:
    """Checks one declared input. Every refusal names this field and quotes its help as the reason."""

    def __init__(self, spec: FieldSpec) -> None:
        self._spec = spec

    @classmethod
    def of(cls, spec: FieldSpec) -> Field:
        """The checks of one declared field, read from its engine record."""
        return cls(spec)

    def __getattr__(self, name: str):
        """Every declared attribute is the record's own, under the record's name."""
        return getattr(self._spec, name)

    def refuse(
        self,
        refusal_id: RefusalId,
        what: str,
        *,
        rejected: tuple[str, ...] = (),
        missing: tuple[str, ...] = (),
        fault: Fault = Fault.VALUE,
    ) -> Refusal:
        return Refusal(
            what=what,
            why=self.help,
            field=self.name,
            rejected=rejected,
            missing=missing,
            fault=fault,
            refusal_id=refusal_id,
        )

    def refuse_missing(self) -> Refusal:
        return self.refuse(
            RefusalId.MISSING_FACT,
            f"required field '{self.name}' is missing",
            fault=Fault.MISSING,
        )

    def accept_value(self, raw: str) -> object:
        """Check a single-value field (text, enum, int, bool, typesafe) and return its typed value."""
        match self.kind:
            case FieldKind.TEXT:
                return self._accepted(accept_text(self._spec, raw))
            case FieldKind.ENUM:
                return self._accepted(accept_choice(self._spec, raw))
            case FieldKind.INT:
                return self._accepted(accept_integer(self._spec, raw))
            case FieldKind.BOOL:
                return self._accepted(accept_boolean(self._spec, raw))
            case FieldKind.TYPESAFE:
                return self._typesafe(raw)
            case _:
                raise ValueError(f"field '{self.name}' takes items, not a single value")

    def accept_command(self, raw: str) -> list[str]:
        """Read a command field as the one invocation it holds, without a shell. The argv is run later, after all shape checks."""
        return list(self._accepted(accept_command_line(self._spec, raw)))

    def _accepted(self, result):
        """The accepted value, or the refusal of the kind rendered with this field's words."""
        if isinstance(result, FieldRefusal):
            raise self._render(result)
        return result

    def _render(self, refusal: FieldRefusal, *, source: str = "") -> Refusal:
        """The refusal of a generic kind, with the words the record has always given for it."""
        match refusal.reason:
            case RefusalReason.TOO_SHORT:
                return self.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{self.name}' needs at least {refusal.limit} characters, got {refusal.count}",
                )
            case RefusalReason.NOT_IN_CHOICES:
                return self.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{self.name}' must be one of {'|'.join(refusal.choices)}, got '{refusal.value}'",
                )
            case RefusalReason.NOT_AN_INTEGER:
                return self.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{self.name}' must be an integer, got '{refusal.value}'",
                )
            case RefusalReason.NOT_A_BOOLEAN:
                return self.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{self.name}' must be true or false, got '{refusal.value}'",
                )
            case RefusalReason.SHELL_OPERATOR:
                return self._refuse_operator(refusal.operator)
            case RefusalReason.INVALID_COMMAND_LINE:
                return self.refuse(
                    RefusalId.PART_INVALID,
                    f"field '{self.name}' is not a valid command line: {refusal.detail}",
                )
            case RefusalReason.EMPTY_COMMAND:
                return self.refuse(
                    RefusalId.PART_INVALID, f"field '{self.name}' is an empty command"
                )
            case RefusalReason.NO_PREFIX_ID:
                (item,) = refusal.rejected
                return self.refuse(
                    RefusalId.PART_INVALID,
                    f"item '{item}' has no prefix id; write it as 'ID => ...'",
                    rejected=refusal.rejected,
                    fault=Fault.SYNTAX,
                )
            case RefusalReason.MISSING_IDS:
                return self.refuse(
                    RefusalId.MISSING_FACT,
                    f"field '{self.name}' lacks id(s) {', '.join(refusal.missing)} (required by {source})",
                    missing=refusal.missing,
                    fault=Fault.COVERAGE,
                )
        raise ValueError(
            f"the kind refused with {refusal.reason}, which this field does not render"
        )

    def _refuse_operator(self, operator: ShellOperator) -> Refusal:
        """A shell operator outside quotes: named as written, with why no shell would make it work; the HOW repairs it."""
        shown = "a newline" if operator.text == "\n" else f"'{operator.text}'"
        if operator.expands:
            scope = "outside single quotes"
            why = (
                "a POSIX shell would expand it, but the command runs without a shell, so the program receives the text "
                "as written and the check does not mean what the command says; put the value inside single quotes to "
                "keep it literal, or remove it"
            )
        else:
            scope = "outside quotes"
            why = (
                "the command runs without a shell, so the operator would reach the program as an argument and the check "
                "would not run; record one check per revision of this field"
            )
        return Refusal(
            refusal_id=RefusalId.PART_INVALID,
            what=f"field '{self.name}' holds the shell operator {shown} {scope}",
            why=why,
            field=self.name,
            fault=Fault.SHELL_OPERATOR,
        )

    def accept_items(
        self,
        items: list[str],
        root: Path,
        floors: LengthFloors,
        written_by_run: bool = False,
    ) -> list[str]:
        """Check the values of a list, paths, cases or scenarios field. nwcore admitted the count and the blank items before this check. Paths resolve against root and must exist, except a report a command writes when it runs."""
        if self.kind is FieldKind.SCENARIOS:
            self._check_scenarios(items, floors.scenario_data)
        if written_by_run:
            for item in items:
                try:
                    DeclaredPath.parse(item)
                except ValueError as error:
                    raise self.refuse(
                        RefusalId.PART_INVALID,
                        str(error),
                        rejected=(item,),
                        fault=Fault.ABSENT_PATH,
                    ) from None
        if self.kind is FieldKind.PATHS and not written_by_run:
            absent = tuple(
                item for item in items if not self._resolve(item, root).exists()
            )
            if absent:
                raise self.refuse(
                    RefusalId.DANGLING_REFERENCE,
                    f"field '{self.name}' names a path that does not exist: {', '.join(absent)}",
                    rejected=absent,
                    fault=Fault.ABSENT_PATH,
                )
        if self.review:
            self._check_reviews(items, floors.review_item)
        return [item.strip() for item in items]

    def _check_scenarios(self, items: list[str], minimum: int) -> None:
        problems: list[str] = []
        vague: list[str] = []
        shaped = False
        for item in items:
            try:
                scenario = Scenario.parse(item)
            except ValueError as error:
                shaped = True
                problems.append(f"'{item}' is not a scenario: {error}")
                continue
            found = [
                f"{label} '{text}' needs a digit, a quote or a literal (true, false, null, none, empty)"
                for label, text in (("GIVEN", scenario.given), ("THEN", scenario.then))
                if not ScenarioRepair.concrete(text, minimum)
            ]
            if found:
                vague.append(item)
            problems += [f"{scenario.identifier}: {problem}" for problem in found]
        if problems:
            raise self.refuse(
                RefusalId.CHECK_FAILED,
                f"field '{self.name}' refuses {len(problems)} scenario problem(s): {'; '.join(problems)}",
                rejected=() if shaped else tuple(vague),
                fault=Fault.VALUE if shaped else Fault.NOT_CONCRETE,
            )

    def repaired_item(self, item: str, scenario_minimum: int) -> str:
        """The printed repair of one refused item: the part the tool cannot know becomes a placeholder."""
        if self.kind is FieldKind.SCENARIOS:
            return ScenarioRepair.of(item, scenario_minimum)
        return MessageItem.repair(item)

    def worked_example(self) -> str | None:
        """One labelled example of the accepted form of this field, or None when the field has none to show."""
        if self.kind is FieldKind.SCENARIOS:
            return ScenarioRepair.EXAMPLE
        if self.contract == "message":
            return MessageItem.EXAMPLE
        return None

    def _check_reviews(self, items: list[str], minimum: int) -> None:
        problems: list[str] = []
        for item in items:
            try:
                ReviewItem.parse(item, minimum)
            except ValueError as error:
                problems.append(f"'{item}' is not a review: {error}")
        if problems:
            raise self.refuse(
                RefusalId.CHECK_FAILED,
                f"field '{self.name}' refuses {len(problems)} review(s): {'; '.join(problems)}",
            )

    def identifiers_of(self, texts: list[str] | tuple[str, ...]) -> list[str]:
        """The ids the items open with: a scenario's ID before its first '|', else the prefix id."""
        if self.kind is FieldKind.SCENARIOS:
            identifiers = [Scenario.identifier_of(text) for text in texts]
        else:
            identifiers = [PrefixedItem(str(text)).identifier for text in texts]
        return [identifier for identifier in identifiers if identifier is not None]

    def read_single_file(self, items: list[str], root: Path) -> str:
        """Read the one file a field names, relative to root."""
        path = self._resolve(items[0], root)
        if not path.is_file():
            raise self.refuse(
                RefusalId.PART_INVALID,
                f"field '{self.name}' must name one readable file, got '{items[0]}'",
            )
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise self.refuse(
                RefusalId.INPUT_UNREADABLE,
                f"field '{self.name}' cannot be read as text: {error}",
            ) from None

    def parse_cases(self, items: list[str]) -> list[CaseSpec]:
        specs: list[CaseSpec] = []
        for item in items:
            try:
                specs.append(CaseSpec.parse(item))
            except ValueError as error:
                raise self.refuse(
                    RefusalId.PART_INVALID,
                    f"case '{item}' is not valid: {error}",
                    rejected=(item,),
                    fault=Fault.SYNTAX,
                ) from None
        return specs

    def refuse_cases(self, failing: list[CaseResult]) -> Refusal:
        """A failing case is not repaired by the tool, so the HOW line keeps it as written for correction."""
        details = "; ".join(
            f"{result.identifier} expected {result.expectation}, observed {result.observed}; {result.differential_text()}"
            for result in failing
        )
        return self.refuse(
            RefusalId.CHECK_FAILED,
            f"{len(failing)} case(s) of '{self.name}' did not hold: {details}",
            fault=Fault.COMMAND,
        )

    def refuse_unproven(self, unproven: list[tuple[CaseResult, str]]) -> Refusal:
        """A case whose kind does not hold against the pre-feature tree proves nothing; HOW is the runnable record with the cases as written, so the executor edits only the cases named."""
        details = "; ".join(
            f"{result.identifier}: {reason}; candidate {result.observed}; {result.differential_text()}"
            for result, reason in unproven
        )
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"{len(unproven)} case(s) of '{self.name}' do not prove the change: {details}",
            why="a probe case proves the change only when its kind is checked against the pre-feature tree: kind=new needs an argv that fails there and prints baseline-contains=TEXT; kind=preserve needs an argv that holds on both trees and protects=PATH, a file changed from BASE to HEAD",
            field=self.name,
            fault=Fault.COMMAND,
        )

    def timed_out(self, seconds: int, *, limit: CommandBoundLimit) -> Refusal:
        """The refusal of a command the tool stopped at its bound: it gave no exit and wrote no report, so nothing is proven."""
        how = (
            f"declare a longer bound for this record with --{self.bound} SECONDS (at most {limit.ceiling}), "
            "or make the command faster; then record this step again"
            if self.bound is not None
            else f"declare a longer command.bound in .nwave/config.json (at most {limit.ceiling} seconds), "
            "or make the command faster; then record this step again"
        )
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"command for '{self.name}' was stopped after {seconds} seconds, its time bound",
            why=f"the bound is the command's own running time (the wait for a place is not counted), and a command stopped at its bound gives no exit and no report, so it proves nothing; the default bound is {limit.default} seconds",
            how=how,
            field=self.name,
            fault=Fault.COMMAND,
        )

    def no_report(  # noqa: PLR0913 - one keyword per fact the refusal names
        self,
        report: str,
        where: Path,
        exit_code: int | None,
        *,
        copied: bool,
        command: Sequence[str] = (),
        reason: str = "",
        output_note: str = "",
    ) -> Refusal:
        """The refusal of a command that wrote no report. ``where`` is the folder the command ran in, already absolute: the caller resolves it, so this decision reads no file system. A run the tool stopped before its exit gives the reason the tool gave; a run that ended names its exit and what it printed (``output_note``, a clause the caller built). Every branch names the command and the absolute report path and folder it looked in."""
        absolute = where / DeclaredPath.parse(report).text
        shown = shlex.join(command) if command else "the command"
        if reason and exit_code is None:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"'{self.name}' wrote no report at '{absolute}' and its command gave no exit code",
                why=f"the tool stopped the command before it ran to an exit, so no test ran and no test is judged: {reason}",
                how=f"fix the reason named in WHY, then run `{shown}` by hand in '{where}' and check that it writes the report at '{absolute}'; then record this step again",
                field=self.name,
                fault=Fault.COMMAND,
            )
        if exit_code not in (0, None):
            where_copied = (
                " (the declared test files are copied there first; the directory stays until the next RED run)"
                if copied
                else ""
            )
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"'{self.name}' ran and exited {exit_code}, but wrote no report at '{report}'",
                why=f"the tool reads only the report the command writes, and cannot tell a compile error from a runner that cannot write this report format, so no test is judged{output_note}",
                how=f"run {shown} by hand in '{where}'{where_copied} and read what it prints: if it prints failing tests, make the runner write an open JUnit XML report at '{report}' (a reporter option, a configuration file, or a converter step inside the command); if it prints a compile or setup error, fix that error; then record this step again",
                field=self.name,
                fault=Fault.COMMAND,
            )
        if exit_code == 0:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"'{self.name}' exited 0, and wrote no report at '{report}'",
                why=f"the tool cannot tell whether the tests ran and passed or never ran, because it reads only the report the command writes, so no test is judged{output_note}",
                how=f"run {shown} by hand in '{where}' and read what it prints; make the runner write an open JUnit XML report at '{report}' (a reporter option, a configuration file, or a converter step inside the command); then record this step again",
                field=self.name,
                fault=Fault.COMMAND,
            )
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"'{self.name}' wrote no report at '{report}': the tests did not run (a compile error, a missing tool or a setup stop ends the run before any test)",
            why="without a report no test ran, so no failure in it shows the change",
            how=f"run the command by hand in '{where}', read its first error line, and make it write the report at '{report}'",
            field=self.name,
            fault=Fault.COMMAND,
        )

    def check_outcome(
        self,
        outcome: CommandOutcome,
        kept_at: Path | None = None,
        *,
        limit: CommandBoundLimit,
    ) -> None:
        """A refused command keeps its last output lines in the refusal, and names the file its full output was kept in."""
        verdict = judge_outcome(command_facts(outcome, None), self.expect, False)
        if verdict.kind is not CommandVerdictKind.ACCEPTED:
            raise self.outcome_refusal(verdict, outcome, kept_at, limit=limit)

    def outcome_refusal(
        self,
        verdict: CommandVerdict,
        outcome: CommandOutcome,
        kept_at: Path | None = None,
        *,
        limit: CommandBoundLimit,
    ) -> Refusal:
        """The refusal of a command's outcome verdict: the words of this field for each refusal kind of the nwcore judge."""
        kept = "" if kept_at is None else f"; full output kept in {kept_at}"
        match verdict.kind:
            case CommandVerdictKind.TIMED_OUT:
                return self.timed_out(verdict.seconds, limit=limit)
            case CommandVerdictKind.NOT_FINISHED:
                return self.refuse(
                    RefusalId.CHECK_FAILED,
                    f"command for '{self.name}' did not finish: {verdict.reason}",
                    fault=Fault.COMMAND,
                )
            case CommandVerdictKind.EXIT_NOT_PASS:
                return self.refuse(
                    RefusalId.CHECK_FAILED,
                    f"command for '{self.name}' exited {verdict.exit_code} but expect is pass{self._tail(outcome)}{kept}",
                    fault=Fault.COMMAND,
                )
            case CommandVerdictKind.PASSED_NOT_FAIL:
                return self.refuse(
                    RefusalId.CHECK_FAILED,
                    f"command for '{self.name}' exited 0 but expect is fail{self._tail(outcome)}{kept}",
                    fault=Fault.COMMAND,
                )

    def report_refusal(  # noqa: PLR0913 - one keyword per fact the refusal names
        self,
        verdict: CommandVerdict,
        report: str,
        where: Path,
        *,
        limit: CommandBoundLimit,
        command: Sequence[str] = (),
        output_note: str = "",
    ) -> Refusal:
        """The refusal of a command's report verdict: a run stopped at its bound, a missing, an unreadable or a test-less report. ``where`` is the folder the command ran in, absolute: the caller resolves it."""
        match verdict.kind:
            case CommandVerdictKind.TIMED_OUT:
                return self.timed_out(verdict.seconds, limit=limit)
            case CommandVerdictKind.NO_REPORT:
                return self.no_report(
                    report,
                    where,
                    verdict.exit_code,
                    copied=False,
                    command=command,
                    reason=verdict.reason,
                    output_note=output_note,
                )
            case CommandVerdictKind.UNREADABLE_REPORT:
                return self.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{self.name}' wrote '{report}', which is not a readable report: {verdict.reason}",
                    fault=Fault.COMMAND,
                )
            case CommandVerdictKind.NO_TESTS:
                return self.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{self.name}' wrote '{report}', which names no test: no test ran, so the run proves nothing",
                    fault=Fault.COMMAND,
                )

    @staticmethod
    def _tail(outcome: CommandOutcome) -> str:
        lines = [line.strip() for line in outcome.output_tail if line.strip()][-3:]
        return f"; last output: {' | '.join(lines)}" if lines else ""

    def check_coverage(
        self, items: list[str], required: list[str] | tuple[str, ...], source: str
    ) -> None:
        """Every required id must open at least one item. With prefix_ids, every item must open with one."""
        refusal = coverage_refusal(self._spec, items, required)
        if refusal is not None:
            raise self._render(refusal, source=source)

    def check_identifiers(
        self, identifiers: list[str], required: list[str] | tuple[str, ...], source: str
    ) -> None:
        """Every required id must be the identifier of at least one item."""
        refusal = missing_identifiers(identifiers, required)
        if refusal is not None:
            raise self._render(refusal, source=source)

    def check_answers(
        self, items: list[str], asked: tuple[QuestionRow, ...]
    ) -> dict[str, ReviewAnswer]:
        """Each item answers one asked row, yes or no, in the shared answer form, and is read into its answer. An item for a row
        the size does not ask, a word other than yes or no, and evidence below a declared floor are refused, all in one pass.
        The verdict the answers derive is not decided here: review_standing derives it."""
        asked_ids = {row.id for row in asked}
        problems: list[str] = []
        rejected: list[str] = []
        answers: dict[str, ReviewAnswer] = {}
        for item in items:
            identifier = PrefixedItem(item).identifier
            if identifier not in asked_ids:
                problems.append(f"{identifier}: is not a row this size asks")
                rejected.append(item)
                continue
            try:
                answer = parse_item(item)
            except ValueError as error:
                problems.append(f"{identifier}: {error}")
                rejected.append(item)
                continue
            result = accept_evidence(self._spec, answer.locator or "")
            if isinstance(result, FieldRefusal):
                problems.append(
                    f"{identifier}: evidence is shorter than {result.limit} characters"
                )
                rejected.append(item)
                continue
            answers[identifier] = answer
        if problems:
            raise self.refuse(
                RefusalId.PART_INVALID,
                f"field '{self.name}' refuses {len(problems)} answer(s): {'; '.join(problems)}",
                rejected=tuple(rejected),
                missing=(),
            )
        return answers

    def check_evidence(self, items: list[str]) -> None:
        """Each item with one of the fixed ids gives a verdict: pass, fixed or n/a, and fail or debt are refused. Its evidence
        is checked against evidence_chars only where a floor is declared; the verdict word is checked on every schema."""
        problems: list[str] = []
        rejected: list[str] = []
        missing: list[str] = []
        for item in items:
            identifier = PrefixedItem(item).identifier
            if identifier not in self.ids:
                continue
            try:
                verdict = SelfReviewVerdict.parse(item)
            except ValueError as error:
                problems.append(f"{identifier}: {error}")
            else:
                result = accept_evidence(self._spec, verdict.evidence)
                if not isinstance(result, FieldRefusal):
                    continue
                problems.append(
                    f"{identifier}: {verdict.word} evidence is shorter than {result.limit} characters"
                )
            rejected.append(item)
            missing.append(identifier)
        if problems:
            raise self.refuse(
                RefusalId.PART_INVALID,
                f"field '{self.name}' refuses {len(problems)} answer(s): {'; '.join(problems)}",
                rejected=tuple(rejected),
                missing=tuple(missing),
            )

    def placeholder(self) -> str:
        """What a HOW line shows where the executor must supply content the tool cannot know."""
        match self.kind:
            case FieldKind.TEXT:
                return f"<text of at least {max(self.min_chars, 1)} characters>"
            case FieldKind.ENUM:
                return f"<one of {'|'.join(self.choices)}>"
            case FieldKind.INT:
                return "<integer>"
            case FieldKind.BOOL:
                return "<true|false>"
            case FieldKind.PATHS:
                return "<existing path>"
            case FieldKind.CASES:
                return "<ID | ARGV | EXPECT>"
            case FieldKind.SCENARIOS:
                return "<ID | PROMISE | GIVEN ... | WHEN ... | THEN ...>"
            case FieldKind.CONFLICTS:
                return "<ID | NONE | reason> or <ID | CONFLICT | existing behaviour | question?>"
            case FieldKind.COMMAND:
                return {
                    "pass": "<command exiting 0>",
                    "fail": "<command exiting non-zero>",
                }.get(self.expect or "", "<command>")
            case FieldKind.LIST if self.covers is not None:
                return "<ID => test that proves it>"
            case FieldKind.LIST if self.covers_sentences is not None:
                return "<ID => promise ids, or not-testable: reason>"
            case FieldKind.LIST if self.cross_with is not None:
                return "<ID => case => expected result>"
            case FieldKind.LIST if self.ids:
                return (
                    "<ID: yes - evidence | no - reason>"
                    if self.rows is not None
                    else "<ID: pass - evidence | fixed:evidence | n/a:reason>"
                )
            case FieldKind.LIST if self.decides is not None:
                return "<ID: decision>"
            case _:
                return "<item>"

    def template_for(self, identifier: str) -> str:
        """The item a HOW line shows for a required id that is still missing."""
        if self.kind is FieldKind.SCENARIOS:
            return f"<ID> | {identifier} | <GIVEN concrete data> | <WHEN concrete input> | <THEN concrete observable result>"
        if self.kind is FieldKind.CONFLICTS:
            return f"{identifier} | <NONE | reason> or <CONFLICT | existing behaviour | question ending with ?>"
        if self.decides is not None:
            return f"{identifier}: <decision>"
        if self.covers_sentences is not None:
            return f"{identifier} => <promise ids, or not-testable: reason>"
        if self.cross_with is not None:
            return f"{identifier} => <case> => <expected result>"
        if self.needs_ids is not None:
            return f"{identifier} | <argv> | <expectation>"
        if self.covers is not None:
            return f"{identifier} => <test that proves it>"
        if self.rows is not None:
            return f"{identifier}: yes - <evidence> | no - <reason>"
        return f"{identifier}: pass - <evidence> | fixed:<evidence> | n/a:<reason>"

    def _typesafe(self, raw: str) -> str:
        try:
            return TypesafeOutcome.parse(raw).text
        except ValueError as error:
            raise self.refuse(
                RefusalId.PART_INVALID, f"field '{self.name}': {error}"
            ) from None

    @staticmethod
    def _resolve(item: str, root: Path) -> Path:
        path = Path(item)
        return path if path.is_absolute() else root / path

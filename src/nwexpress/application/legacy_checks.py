from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from nwcore.checks import (
    CommandProbe,
    CommandSpec,
    CommandVerdictKind,
    run_command_pair,
    step_facts,
)
from nwcore.command.command_outcome import CommandOutcome
from nwcore.engine.checked import Checked
from nwcore.engine.rejected import Rejected
from nwcore.junit.no_report import NoReport
from nwcore.junit.test_name import TestName
from nwcore.kinds.prefixed_item import PrefixedItem
from nwcore.mode import PRE_FEATURE, REFACTOR, FieldKind
from nwcore.result.outcome import Built
from nwcore.review.carried_review import Carried
from nwcore.review.derived_verdict import (
    DerivedIncomplete,
    DerivedRejected,
    DerivedVerdict,
)
from nwcore.review.file_reason import FileReason
from nwcore.review.form_fix_only import FormFixOnly
from nwcore.review.form_fix_site import FormFixSite
from nwcore.review.not_form_fix_only import NotFormFixOnly
from nwcore.review.prose_only import ProseOnly
from nwcore.review.question_answerer import QuestionAnswerer
from nwexpress.application import (
    review_questions,
    review_standing,
    rework,
    slice_review,
)
from nwexpress.application.baseline_compare import BaselineCompare
from nwexpress.application.case_differential import CaseDifferential
from nwexpress.application.diff_contracts import DiffContracts
from nwexpress.application.formal_model_check import FormalModelCheck
from nwexpress.application.how_line import HowLine
from nwexpress.application.prereview_run import PrereviewRun
from nwexpress.application.red_run import RedRun
from nwexpress.application.refactor_verification import RefactorVerification
from nwexpress.application.refactoring_check import Refactoring
from nwexpress.application.test_names import DeclaredTestNames
from nwexpress.domain import prereview, review_gate
from nwexpress.domain.candidate_binding import binding_refusal
from nwexpress.domain.case_result import CaseResult
from nwexpress.domain.case_spec import CaseSpec
from nwexpress.domain.command_bound import CommandBound
from nwexpress.domain.conflict_coverage import ConflictCoverage
from nwexpress.domain.conflict_decisions import ConflictDecisions
from nwexpress.domain.contract_outcome import ContractOutcome
from nwexpress.domain.declared_path import TEST_FILES
from nwexpress.domain.edge_matrix import EdgeMatrix
from nwexpress.domain.fault import Fault
from nwexpress.domain.field import Field
from nwexpress.domain.law_item import LawItem
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.message_item import MessageItem
from nwexpress.domain.observed_candidate import Observed
from nwexpress.domain.output_limits import OutputLimits
from nwexpress.domain.prediction import Prediction
from nwexpress.domain.printed_output import printed_clause
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.request_sentences import RequestSentences
from nwexpress.domain.scenario_coverage import ScenarioCoverage
from nwexpress.domain.sentence_coverage import SentenceCoverage
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.candidate_git import CandidateGit
from nwexpress.infrastructure.candidate_reader import read_candidate
from nwexpress.infrastructure.command_runner import CommandRunner
from nwexpress.infrastructure.judges_module import judges_of_tool
from nwexpress.infrastructure.report_files import FileReports


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.checks.finding import Finding
    from nwcore.domain.journal.journal import Journal
    from nwcore.domain.rigor.command_bound_limit import CommandBoundLimit
    from nwcore.mode import Mode, Size, StepSpec
    from nwcore.mode.judge_decl import JudgeDecl
    from nwcore.review.not_prose_only import NotProseOnly
    from nwcore.review.review_answer import ReviewAnswer
    from nwcore.review.review_log import ReviewLog
    from nwexpress.application.prose_carry_port import ProseCarryPort
    from nwexpress.domain.slice_plan import SlicePlan
    from nwexpress.infrastructure.workspace import Workspace


ANSWERED_FOR = "answered_for"
"""The journal key that keeps the candidate a rows field's answers were given for; a replay over another candidate refuses them."""


def _declared_fields(step: StepSpec) -> tuple[Field, ...]:
    """The declared fields of a step, each read through the checks that decide a value of that field."""
    return tuple(Field.of(spec) for spec in step.fields)


def _declared_field(step: StepSpec, name: str) -> Field | None:
    """The declared field of the step with that name, read through its checks; None when the step declares no such field."""
    spec = step.field(name)
    return None if spec is None else Field.of(spec)


def judged_refusal(found: tuple[tuple[JudgeDecl, Finding], ...]) -> Refusal:
    """The refusal of a record a judge refused: what each judge found, why it stands, and how to change it or remove the judge.
    The finding's kind, subject and details are shown as the judge returned them; the reason and the removal condition come from its row."""
    return Refusal(
        refusal_id=RefusalId.CHECK_FAILED,
        what="; ".join(
            f"judge '{decl.id}' found {finding.kind} in {finding.subject}"
            for decl, finding in found
        ),
        why="; ".join(
            f"{finding.details}; judge '{decl.id}' is kept because {decl.reason}"
            for decl, finding in found
        ),
        how="; ".join(
            f"change {finding.subject} so that judge '{decl.id}' finds no {finding.kind}, "
            f"or remove the judge when {decl.remove_when}"
            for decl, finding in found
        ),
    )


def unverified_refusal(step_id: str, missing: tuple[str, ...]) -> Refusal:
    """The refusal of a record whose judge the judges module does not hold: the record is not appended, so a step is never accepted without a check its flow declares."""
    return Refusal(
        refusal_id=RefusalId.CHECK_FAILED,
        what=f"step '{step_id}' cannot be verified: its judge '{missing[0]}' has no function in the judges module",
        why="a judged step is recorded only when every judge it declares runs, and a record that skipped one would be accepted without its check",
        how=f"add a function named '{missing[0]}' to the judges module, or remove the [[check]] row that names it, then record the step again",
    )


def declared_judges() -> dict[str, Any]:
    """The judges of the tool as the nwcore judge loop calls them. Each judge reads the step's admitted values as facts, one per
    admitted field, the form the nwexpress judges have always read, so a judge's findings are the same."""
    return {name: _reads_facts(judge) for name, judge in judges_of_tool().items()}


def _reads_facts(judge: Any) -> Any:
    def run(values: Any) -> Any:
        return judge(step_facts(tuple(values.admitted), values.admitted))

    return run


class LegacyChecks:
    """The check body of a record, registered as the one check the nwcore engine runs after its preconditions and its
    admission. It decides the values and warnings the record stores, or raises the nwexpress refusal, which run hands back."""

    def __init__(
        self,
        workspace: Workspace,
        workflow: Mode,
        size: Size | None,
        plan_of: Callable[[], SlicePlan | None],
        root: Path,
        bound: int,
        limit: CommandBoundLimit,
        floors: LengthFloors,
        how: HowLine,
        home: Path,
        carry: ProseCarryPort,
        clock: Callable[[], str],
        replaying: bool = False,
    ) -> None:
        self._carry = carry
        self._clock = clock
        self._home = home
        self._carried: list[Carried] = []
        self._pending: Carried | None = None
        self._floors = floors
        self._workspace = workspace
        self._workflow = workflow
        self._schema = workflow
        self._size = size
        self._plan_of = plan_of
        self._replaying = replaying
        self._root = root
        self._bound = bound
        self._limit = limit
        self._runner = CommandRunner()
        baseline = BaselineStore(workspace).read()
        self._differential = CaseDifferential(
            self._runner, baseline, workspace.directory
        )
        self._contracts = DiffContracts(baseline, floors)
        self._refactor = RefactorVerification(
            baseline, self._runner, workspace.directory, home
        )
        self._formal_model = FormalModelCheck(self._contracts)
        self._red = RedRun(self._runner, workspace, baseline, limit, self._clock)
        self._refactoring = Refactoring(self._runner, workspace, baseline, bound, limit)
        self._compared = BaselineCompare(
            self._runner, baseline, workspace.directory, limit
        )
        self._probe = CommandProbe(runner=self._runner, reports=FileReports())
        # A declared command gets a longer bound than a command field: it may first wait its turn on a project lock,
        # so it runs to the catalog's ceiling, the longest bound a declared command may hold.
        self._prereview = PrereviewRun(
            CommandRunner(timeout_s=limit.ceiling),
            CandidateGit(),
        )
        self._how = how

    @property
    def carried(self) -> tuple[Carried, ...]:
        """The reviews this check let hold for a later candidate over a prose-only change, as log lines still to be numbered.
        The recorder writes them to the review log once the record is kept; a refused record leaves the log as it was."""
        return tuple(self._carried)

    def run(
        self,
        step: StepSpec,
        admitted: dict[str, Any],
        journal: Journal,
        log: ReviewLog,
    ) -> Built[Checked] | Rejected:
        """The check of a record, after its preconditions and its admission: the values and warnings it decides, or the
        refusal it raised, handed back to the engine as the payload."""
        self._pending = None
        try:
            checked = self._check(step, admitted, journal, log)
            if self._pending is not None:
                self._carried.append(self._pending)
            return Built(checked)
        except Refusal as refusal:
            return Rejected(refusal)

    def _check(
        self,
        step: StepSpec,
        admitted: dict[str, Any],
        journal: Journal,
        log: ReviewLog,
    ) -> Checked:
        """The check body of a record, from the field acceptance through the prereview receipt: the values and the
        warnings the record stores. Its refusals are raised here and caught by run."""
        root = self._root
        self._refuse_frozen(step, log)
        values, commands = self._accept(step, admitted, root)
        self._refuse_unreviewed(step, log, root, journal)
        self._refuse_absent_required(step, values)
        sentences = self._request_sentences(step, values, root)
        self._check_coverage(step, journal, values, sentences, root)
        self._check_decided(step, journal, values)
        self._refactoring.check_pairing(step, values, commands)
        superseded: list[str] = []
        implemented = journal.recorded(step.id) and self._implementation_recorded(
            journal
        )
        fallback_notes: list[str] = []
        commanded = {field.name: argv for field, argv in commands}
        covered = {
            field.fallback
            for field, _argv in commands
            if field.fallback is not None and field.fallback in commanded
        }
        for field, argv in commands:
            if field.name in covered:
                continue
            if field.runs_on == PRE_FEATURE:
                values[field.name] = self._red.observe(
                    field,
                    argv,
                    root,
                    self._expected_failures(field, values),
                    self._report_path(step, field, values),
                    self._declared_tests(values),
                    CommandBound.resolve(field, values, self._bound, self._limit),
                )
            elif field.runs_on == REFACTOR:
                values[field.name] = self._refactoring.receipts(
                    field, argv, values, root, journal
                )
            elif field.compare_baseline:
                values[field.name] = self._compared.observe(
                    field,
                    argv,
                    root,
                    CommandBound.resolve(field, values, self._bound, self._limit),
                )
            else:
                value, note, superseded_name = self._declared_command(
                    step, field, argv, commanded, values, root, implemented
                )
                values[field.name] = value
                if note is not None:
                    fallback_notes.append(note)
                if superseded_name is not None:
                    superseded.append(superseded_name)
        warnings = [
            *fallback_notes,
            *(self._superseded_warning(name) for name in superseded),
        ]
        warnings += self._formal_model.check(step, values, root)
        warnings += self._check_verifications(step, values, journal, root, commands)
        warnings += self._check_contracts(step, values, root, journal)
        warnings += self._run_cases(step, values, root, journal)
        if sentences is not None:
            values[RequestSentences.KEY] = sentences.to_values()
        # Last, so that a remote verification is requested only for a record that nothing else refuses.
        if step.prereview:
            values[prereview.KEY] = self._prereview.receipt(
                step, root, journal, self._keep_text
            )
        return Checked(values=values, warnings=tuple(warnings))

    def _refuse_frozen(self, step: StepSpec, log: ReviewLog) -> None:
        """A packet froze the candidate and no verdict judges it: the record is refused before anything is decided or written."""
        frozen = review_gate.frozen_without_verdict(log)
        if frozen is None or self._candidate_moved_on(frozen):
            return
        raise Refusal(
            what=f"step '{step.id}' is not recorded: candidate {frozen} is frozen for review and has no verdict",
            why="the reviewer judges the candidate the packet froze; a record made after the freeze belongs to a candidate nobody has judged, and starts a new review round",
            how="the independent reviewer records its verdict for this candidate with the commands the packet printed; this refusal lifts when that verdict is recorded",
            refusal_id=RefusalId.STEP_REFUSED,
        )

    def _candidate_moved_on(self, frozen: str) -> bool:
        """The candidate on disk is no longer the frozen one: the rework went on, the freeze judges nothing now, and a record belongs to the next packet."""
        observed = read_candidate(self._root)
        if not isinstance(observed, Observed):
            return False
        identity = observed.identity.text
        return identity != frozen and not isinstance(
            self._carry.carry(self._root, self._home, frozen, identity), ProseOnly
        )

    def _refuse_unfinished_slices(self, log: ReviewLog) -> None:
        """At a size reviewed per slice the examination is due once, after the last slice holds a review of its own
        (ADR-CORE-004 Amendment 7). Refused while a slice remains after the current one, or the last slice has no packet."""
        if not self._workflow.size_rules.reviewed_per_slice(self._size):
            return
        plan = self._plan_of()
        if plan is None:
            return
        if plan.current < plan.count:
            raise Refusal(
                what=f"StepRefused: step 'examine' is not due: slice {plan.current} of {plan.count} is not the last slice",
                why="the examination judges the complete feature once, after the last slice is accepted; a slice still to come has no review yet",
                how=f"accept slice {plan.current} of {plan.count} with nwexpress packet --kind review and review close, run nwexpress slice next, then review slice {plan.count} of {plan.count} and record examine again",
                refusal_id=RefusalId.STEP_REFUSED,
            )
        if slice_review.current_packet_candidate(plan, log) is None:
            raise Refusal(
                what=f"StepRefused: step 'examine' is not due: slice {plan.current} of {plan.count} has no review of its own",
                why="the examination judges the complete feature once, after the last slice holds an accepted review; the candidate of the earlier slice does not count for the last one",
                how=f"review slice {plan.count} of {plan.count} with nwexpress packet --kind review and review close, then record examine again",
                refusal_id=RefusalId.STEP_REFUSED,
            )

    def _form_fix(
        self,
        root: Path,
        accepted: str,
        observed: str,
        fixes: tuple[ReviewAnswer, ...],
    ) -> FormFixOnly | NotFormFixOnly:
        """Whether the change since the accepted candidate fixes the cited form findings and nothing else. A finding whose
        locator names no PATH:LINE cannot be located, so it defeats the proof and the old path (a new round) applies."""
        sites = tuple(FormFixSite.of(answer.locator) for answer in fixes)
        unlocated = [
            FileReason(
                answer.question,
                f"its locator {answer.locator!r} names no PATH:LINE, so the fix cannot be located",
            )
            for answer, site in zip(fixes, sites, strict=True)
            if site is None
        ]
        if unlocated:
            return NotFormFixOnly(tuple(unlocated))
        located = tuple(site for site in sites if site is not None)
        return self._carry.form_fix(root, accepted, observed, located)

    def _verifications_hold(
        self, journal: Journal, root: Path
    ) -> tuple[FileReason, ...]:
        """The second proof of a form fix: each declared command that must pass, run again on the candidate now, ends as it
        ended when its step was recorded. The runner is the one that recorded it, so the run goes through the same queue and
        within the same bound; a command that cannot be run again, or ends differently, is a reason."""
        reasons: list[FileReason] = []
        for spec in self._schema.steps:
            for field in spec.fields:
                if field.kind is not FieldKind.COMMAND or field.expect != "pass":
                    continue
                kept = journal.latest_value(spec.id, field.name)
                if kept is None:
                    continue  # the step is not recorded yet, or the field was not given: there is no earlier end to compare
                if (
                    not isinstance(kept, dict)
                    or not kept.get("argv")
                    or kept.get("exit_code") is None
                ):
                    reasons.append(
                        FileReason(
                            f"{spec.id}.{field.name}",
                            "its recorded value holds no argument vector or no exit code, so the declared command cannot be run again and the fix cannot be shown to keep its result",
                        )
                    )
                    continue
                outcome = self._runner.run(list(kept["argv"]), root)
                if outcome.exit_code != kept.get("exit_code"):
                    reasons.append(
                        FileReason(
                            f"{spec.id}.{field.name}",
                            f"the declared command {' '.join(kept['argv'])!r} ended with {kept.get('exit_code')} when the step was recorded and ends with {outcome.exit_code} on the fixed candidate",
                        )
                    )
        return tuple(reasons)

    def _refuse_unreviewed(
        self, step: StepSpec, log: ReviewLog, root: Path, journal: Journal
    ) -> None:
        """The handoff at the sizes reviewed on the delivery, and the examine at the examined sizes, need an accepted review of the candidate on disk."""
        if not review_gate.applies(step.id, self._size, self._workflow.size_rules):
            return
        if step.id == "examine":
            self._refuse_unfinished_slices(log)
        observed = read_candidate(root)
        identity = observed.identity.text if isinstance(observed, Observed) else None
        frozen = log.latest_packet
        carried: Carried | None = None
        not_carried: NotProseOnly | NotFormFixOnly | None = None
        lists = review_questions.lists_of_workspace(self._workspace)
        production = review_questions.production_of(self._workspace)
        form_fixes = rework.open_form_fixes(
            log, self._size, lists, production=production
        )
        if identity is not None and frozen is not None and frozen.candidate != identity:
            if form_fixes:
                # Open form findings are cleared only by a fix of the cited places, whatever else the change is.
                fixed = self._form_fix(root, frozen.candidate, identity, form_fixes)
                held = (
                    self._verifications_hold(journal, root)
                    if isinstance(fixed, FormFixOnly)
                    else ()
                )
                if isinstance(fixed, FormFixOnly) and not held:
                    carried = Carried.of_form(0, "", frozen.candidate, identity, fixed)
                    identity = frozen.candidate
                    form_fixes = ()
                elif isinstance(fixed, FormFixOnly):
                    not_carried = NotFormFixOnly(held)
                else:
                    not_carried = fixed
            else:
                proof = self._carry.carry(root, self._home, frozen.candidate, identity)
                if isinstance(proof, ProseOnly):
                    carried = Carried.of(0, "", frozen.candidate, identity, proof)
                    identity = frozen.candidate
                else:
                    not_carried = proof
        derives = rework.derives_accepted(log, self._size, lists, production=production)
        refused = review_gate.unreviewed(
            log,
            identity,
            derives,
            not_carried,
            tuple(f"{answer.question} at {answer.locator}" for answer in form_fixes),
        )
        if refused is None:
            self._pending = carried
            return
        located = self._how.run_args()
        packet = self._how.command("packet", "--kind", "review", *located)
        answer = self._how.command(
            "review",
            "answer",
            "set",
            *located,
            "--subject",
            "<identity>",
            "--question",
            "<id>",
            "--answer",
            "yes|no|not-judged",
            "--locator",
            "<PATH:LINE or id>",
        )
        close = self._how.command(
            "review",
            "close",
            *located,
            "--reviewer",
            "<id>",
            "--candidate",
            "<identity>",
        )
        how = (
            f"run {packet}, answer each question it prints with {answer}, then {close}"
        )
        if not_carried is not None:
            how += "; this change needs a new round because it is not prose only and does not only fix the cited form findings (the reasons are above; to carry a review over a document change, declare the document's folder in prose.roots of .nwave/config.json and commit it first)"
        elif form_fixes:
            how = (
                "fix each cited form finding in this lane (a change within 5 lines of the cited line), commit it, and record "
                "this step again: the accepted review is carried over a change that only fixes those places, with no new round"
            )
        what, why = refused
        raise Refusal(what, why, how, refusal_id=RefusalId.STEP_REFUSED)

    @staticmethod
    def _refuse_unaccepted(field: Field, derived: DerivedVerdict) -> None:
        """A rows field refuses the record unless its derived verdict is accepted: a missing row names itself, a no names the
        row and says to fix it now, then record the step again; an accepted verdict refuses nothing."""
        if isinstance(derived, DerivedIncomplete):
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"field '{field.name}' is missing the rows the size asks: {', '.join(derived.missing)}",
                missing=derived.missing,
            )
        if isinstance(derived, DerivedRejected):
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"field '{field.name}' refuses the self-review: {', '.join(derived.ids)} answered no; fix it now, then record the step again with yes and its evidence",
                rejected=tuple(derived.ids),
                missing=(),
            )

    def _candidate_identity(self, root: Path) -> str | None:
        """The identity of the candidate on disk, or None when no candidate is observed."""
        observed = read_candidate(root)
        return observed.identity.text if isinstance(observed, Observed) else None

    def _refuse_stale_answers(
        self,
        step: StepSpec,
        field: Field,
        asked: tuple,
        journal: Journal,
        identity: str | None,
    ) -> None:
        """A replay re-records a rows field from its kept answers, and those answers hold only for the candidate they were given
        for: a replay over another candidate refuses and names the rows to answer again (ADR-CORE-004 A5). A record that is not a
        replay is an answer given now, so it is never refused here."""
        text = binding_refusal(
            self._replaying,
            journal.latest_value(step.id, ANSWERED_FOR),
            identity,
            tuple(row.id for row in asked),
        )
        if text is not None:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"field '{field.name}' {text}",
                missing=tuple(row.id for row in asked),
            )

    def _refuse_absent_required(self, step: StepSpec, values: dict[str, Any]) -> None:
        for field in _declared_fields(step):
            if self._size in field.required_sizes and field.name not in values:
                raise field.refuse_missing()

    def _implementation_recorded(self, journal: Journal) -> bool:
        """True once some step has recorded a passing command: the implementation exists and a RED command is not expected to fail any more."""
        return any(
            journal.recorded(step.id)
            and any(
                field.kind is FieldKind.COMMAND and field.expect == "pass"
                for field in step.fields
            )
            for step in self._schema.steps
        )

    @staticmethod
    def _superseded_warning(name: str) -> str:
        return (
            f"'{name}' exited 0 although its expect is fail: the implementation exists now, so this revision "
            "records the run it observed; the RED result of the first revision of this step stands"
        )

    def _accept(
        self, step: StepSpec, admitted: dict[str, Any], root: Path
    ) -> tuple[dict[str, Any], list[tuple[Field, list[str]]]]:
        """The record's values and commands from the fields the engine admitted: each field checks its own kind and domain."""
        values: dict[str, Any] = {}
        commands: list[tuple[Field, list[str]]] = []
        targets = frozenset(field.report for field in step.fields if field.report)
        for field in _declared_fields(step):
            if field.name not in admitted:
                continue
            given = admitted[field.name]
            if field.kind.is_multi:
                values[field.name] = field.accept_items(
                    list(given), root, self._floors, field.name in targets
                )
            elif field.kind is FieldKind.COMMAND:
                commands.append((field, field.accept_command(given)))
            else:
                values[field.name] = field.accept_value(given)
        return values, commands

    def _request_sentences(
        self, step: StepSpec, values: dict[str, Any], root: Path
    ) -> RequestSentences | None:
        """The sentences of the request file that the step's sentence map must cover, if the step maps any."""
        mapper = next(
            (field for field in step.fields if field.covers_sentences is not None),
            None,
        )
        if mapper is None or mapper.covers_sentences is None:
            return None
        source = _declared_field(step, mapper.covers_sentences)
        if source is None:
            return None
        items = values.get(source.name)
        if items is None:
            raise source.refuse_missing()
        sentences = RequestSentences.from_text(source.read_single_file(items, root))
        if not sentences.sentences:
            raise source.refuse(
                RefusalId.PART_INVALID,
                f"field '{source.name}' holds no sentence to map",
            )
        return sentences

    def _check_verifications(
        self,
        step: StepSpec,
        values: dict[str, Any],
        journal: Journal,
        root: Path,
        commands: list[tuple[Field, list[str]]],
    ) -> list[str]:
        """The named checks of the step's fields, run after its commands so a report a command writes is read as written.

        A check returns the notices of what it took out of the requirement; they reach the record as warnings. A check that
        needs the command which writes its report receives that command's argument vector.
        """
        green = {command.report: argv for command, argv in commands if command.report}
        notices: list[str] = []
        for field in _declared_fields(step):
            if field.verify is not None:
                notices += self._refactor.check(
                    field, values, journal, root, green.get(field.name)
                )
        return notices

    def _check_coverage(
        self,
        step: StepSpec,
        journal: Journal,
        values: dict[str, Any],
        sentences: RequestSentences | None,
        root: Path,
    ) -> None:
        for field in _declared_fields(step):
            if field.decides is not None:
                self._check_decisions(step, field, field.decides, journal, values)
                continue
            if field.name not in values:
                continue
            value = values[field.name]
            if field.names_tests and isinstance(value, list):
                self._check_test_names(field, value, values, root)
            if field.covers is not None:
                available, source = self._reference(step, journal, values, field.covers)
                if not available:
                    raise self._missing_reference(step, field, field.covers)
                required = Field.of(
                    self._schema.field_of(*field.covers)
                ).identifiers_of(source)
                field.check_coverage(
                    value, required, f"{field.covers[0]}.{field.covers[1]}"
                )
            elif field.rows is not None:
                if self._size is None:
                    raise field.refuse(
                        RefusalId.PART_INVALID,
                        f"field '{field.name}' cannot be checked: {review_questions.NOT_RECORDED}",
                    )
                lists = review_questions.lists_of_workspace(self._workspace)
                production = review_questions.production_of(self._workspace)
                asked = review_questions.asked_rows(
                    self._size,
                    lists,
                    QuestionAnswerer(field.rows),
                    production=production,
                )
                if not asked:
                    raise field.refuse(
                        RefusalId.PART_INVALID,
                        f"field '{field.name}' asks no {field.rows} rows at size {self._size}: nothing is derived from no rows",
                    )
                field.check_coverage(
                    value,
                    [row.id for row in asked],
                    f"the {field.rows} rows the size asks",
                )
                identity = self._candidate_identity(root)
                self._refuse_stale_answers(step, field, asked, journal, identity)
                answers = field.check_answers(value, asked)
                if identity is not None:
                    values[ANSWERED_FOR] = identity
                self._refuse_unaccepted(
                    field,
                    review_standing.derive_rows(
                        self._size,
                        QuestionAnswerer(field.rows),
                        answers,
                        lists,
                        production=production,
                    ),
                )
            elif field.ids:
                field.check_coverage(
                    value, field.ids, f"the fixed ids {', '.join(field.ids)}"
                )
                field.check_evidence(value)
            elif field.covers_sentences is not None and sentences is not None:
                SentenceCoverage(
                    field,
                    sentences,
                    self._promise_ids(values),
                    self._floors.not_testable_reason,
                ).check(value)
            elif field.cross_with is not None:
                interfaces = _declared_field(step, field.cross_with)
                if interfaces is None:
                    continue
                EdgeMatrix(
                    field,
                    interfaces,
                    field.categories,
                    self._floors.not_applicable_reason,
                ).check(value, values.get(field.cross_with, []))
            elif field.needs_ids is not None:
                available, source = self._reference(
                    step, journal, values, field.needs_ids
                )
                if not available:
                    raise self._missing_reference(step, field, field.needs_ids)
                required = [
                    item.identifier
                    for item in (PrefixedItem(str(text)) for text in source)
                    if item.identifier is not None and not item.not_applicable
                ]
                field.check_identifiers(
                    [spec.identifier for spec in field.parse_cases(value)],
                    required,
                    f"{field.needs_ids[0]}.{field.needs_ids[1]}",
                )
            elif field.kind is FieldKind.SCENARIOS:
                ScenarioCoverage(
                    field, value, self._sentence_items(step, values)
                ).check()
            elif field.kind is FieldKind.CONFLICTS and sentences is not None:
                ConflictCoverage(
                    field, sentences, value, self._floors.conflict_text
                ).check()

    @staticmethod
    def _check_decided(
        step: StepSpec, journal: Journal, values: dict[str, Any]
    ) -> None:
        """A field another step decides is required when the decision is yes and refused when it is no; an undecided field is not checked yet."""
        for field in _declared_fields(step):
            if field.decided_by is None:
                continue
            decision = journal.latest_value(*field.decided_by)
            if decision is None:
                continue
            source = f"{field.decided_by[0]}.{field.decided_by[1]}"
            given = field.name in values
            if decision == "yes" and not given:
                raise field.refuse(
                    RefusalId.MISSING_FACT,
                    f"'{field.name}' is required because {source} is yes",
                    fault=Fault.MISSING,
                )
            if decision != "yes" and given:
                raise field.refuse(
                    RefusalId.PART_INVALID,
                    f"'{field.name}' is given but {source} is {decision}: nothing is refactored when the design decides against it",
                    fault=Fault.VALUE,
                )

    @staticmethod
    def _expected_failures(field: Field, values: dict[str, Any]) -> list[str]:
        """The test names the oracle maps to promises: each must fail on the pre-feature tree, or it proves no change."""
        names = [
            TestName.of(str(item)).text
            for source in field.must_fail
            for item in values.get(source) or []
        ]
        return [name for name in names if name]

    @staticmethod
    def _declared_tests(values: dict[str, Any]) -> list[str]:
        """The test files the oracle declares in its tests field: the RED copies them and the mapped names are searched in them."""
        return [str(path) for path in values.get(TEST_FILES) or []]

    def _check_test_names(
        self, field: Field, value: list[str], values: dict[str, Any], root: Path
    ) -> None:
        """A test a mapping names must occur in a test file the same record declares: a misspelt or undeclared test is refused at record time."""
        missing = DeclaredTestNames.absent(
            root, self._declared_tests(values), (str(item) for item in value)
        )
        if missing:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"field '{field.name}' names test(s) that no declared test files holds: {', '.join(dict.fromkeys(missing))}",
                fault=Fault.COVERAGE,
            )

    @staticmethod
    def _report_path(step: StepSpec, field: Field, values: dict[str, Any]) -> str:
        """The report path a command field declares: the paths field its report option names, which the record gives."""
        if field.report is None:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"'{field.name}' declares no report: a RED is accepted only through the JUnit XML report its command writes, and this schema names none",
                fault=Fault.SYNTAX,
            )
        target = _declared_field(step, field.report)
        if target is None:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"field '{field.name}' names report field '{field.report}', which the step does not declare",
                fault=Fault.SYNTAX,
            )
        given = values.get(target.name)
        if not given:
            raise target.refuse_missing()
        return str(given[0])

    def _spec(
        self, step: StepSpec, field: Field, argv: list[str], values: dict[str, Any]
    ) -> CommandSpec:
        """A command field as the pair runs it: its bound, then its report path, both refused here before any run."""
        bound = CommandBound.resolve(field, values, self._bound, self._limit)
        report = (
            None if field.report is None else self._report_path(step, field, values)
        )
        return CommandSpec(
            name=field.name,
            argv=tuple(argv),
            expect=field.expect,
            bound=bound,
            report=report,
        )

    def _declared_command(  # noqa: PLR0913, PLR0917
        self,
        step: StepSpec,
        field: Field,
        argv: list[str],
        commanded: dict[str, list[str]],
        values: dict[str, Any],
        root: Path,
        implemented: bool,
    ) -> tuple[dict[str, Any], str | None, str | None]:
        """Runs a declared command through the nwcore pair; returns its value, its fallback note and its superseded name.

        The pair decides the order of the probe, the report, the fallback and the judgement. This method builds the
        words: a report refusal raises before the full output is kept; an outcome refusal raises after it is kept.
        """
        ran = {field.name: field}

        def fallback() -> CommandSpec:
            checker = _declared_field(step, field.fallback)
            ran[checker.name] = checker
            return self._spec(step, checker, commanded[checker.name], values)

        result = run_command_pair(
            self._probe,
            str(root),
            self._spec(step, field, argv, values),
            fallback if field.fallback in commanded else None,
            implemented,
        )
        checker = ran[result.command.name]
        if result.report_verdict is not None:
            raise checker.report_refusal(
                result.report_verdict,
                str(result.command.report),
                root.resolve(),
                limit=self._limit,
                command=result.command.argv,
                output_note=printed_clause(
                    result.observation.run.output,
                    result.command.argv,
                    "; the run printed",
                ),
            )
        run = result.observation.run
        kept = self._keep_text(f"{step.id}.{checker.name}", run.output)
        report = (
            NoReport()
            if result.observation.read is None
            else result.observation.read.payload
        )
        outcome = CommandOutcome.of(run, report, OutputLimits.TAIL_LINES)
        verdict = result.verdict
        if verdict.kind not in (
            CommandVerdictKind.ACCEPTED,
            CommandVerdictKind.SUPERSEDED,
        ):
            raise checker.outcome_refusal(verdict, outcome, kept, limit=self._limit)
        value = outcome.as_value(OutputLimits.SLOWEST_KEPT)
        if result.primary_problem is not None:
            value["fallback"] = {
                "primary_problem": result.primary_problem,
                "used": checker.name,
            }
        note = None
        if checker.name != field.name:
            note = (
                f"'{field.name}' could not start ({result.primary_problem}): its declared fallback "
                f"'{checker.name}' ran instead; the record says so"
            )
        superseded = (
            checker.name if verdict.kind is CommandVerdictKind.SUPERSEDED else None
        )
        return value, note, superseded

    def _keep_text(self, name: str, text: str) -> Path:
        directory = self._workspace.directory / "output"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{name}.txt"
        path.write_text(text, encoding="utf-8")
        return path

    @staticmethod
    def _reference(
        step: StepSpec,
        journal: Journal,
        values: dict[str, Any],
        reference: tuple[str, str],
    ) -> tuple[bool, list[Any]]:
        """The items a reference names: a step that refers to one of its own fields reads this record, any other step reads the journal."""
        source_step, source_field = reference
        if source_step == step.id:
            return source_field in values, list(values.get(source_field) or [])
        return (
            journal.recorded(source_step),
            list(journal.latest_value(source_step, source_field) or []),
        )

    def _missing_reference(
        self, step: StepSpec, field: Field, reference: tuple[str, str]
    ) -> Refusal:
        source_step, source_field = reference
        if source_step == step.id:
            return field.refuse(
                RefusalId.MISSING_FACT,
                f"field '{field.name}' needs field '{source_field}' given in the same record first",
            )
        return field.refuse(
            RefusalId.MISSING_FACT,
            f"field '{field.name}' needs step '{source_step}' recorded first",
        )

    @staticmethod
    def _promise_ids(values: dict[str, Any]) -> tuple[str, ...]:
        promises = values.get(SentenceCoverage.PROMISES, [])
        return tuple(
            identifier
            for identifier in (PrefixedItem(str(text)).identifier for text in promises)
            if identifier is not None
        )

    @staticmethod
    def _sentence_items(step: StepSpec, values: dict[str, Any]) -> list[str]:
        mapper = next(
            (field for field in step.fields if field.covers_sentences is not None),
            None,
        )
        return [] if mapper is None else list(values.get(mapper.name, []))

    def _check_decisions(
        self,
        step: StepSpec,
        field: Field,
        source: tuple[str, str],
        journal: Journal,
        values: dict[str, Any],
    ) -> None:
        """A promise whose sentence has an open CONFLICT is not recorded until that sentence has a decision."""
        _, lines = self._reference(step, journal, values, source)
        ConflictDecisions(
            field,
            [str(line) for line in lines],
            self._sentence_map_of(step, journal, values, source),
            values.get(field.name, []),
            self._floors.conflict_text,
        ).check()

    def _sentence_map_of(
        self,
        step: StepSpec,
        journal: Journal,
        values: dict[str, Any],
        decides: tuple[str, str] | None,
    ) -> list[str]:
        """The sentence map of the step that owns the conflict lines: this record's own map when the step owns them."""
        if decides is None:
            return []
        owner = self._schema.find(decides[0])
        mapper = (
            None
            if owner is None
            else next((f for f in owner.fields if f.covers_sentences is not None), None)
        )
        if mapper is None:
            return []
        _, items = self._reference(step, journal, values, (decides[0], mapper.name))
        return [str(item) for item in items]

    def _check_contracts(
        self, step: StepSpec, values: dict[str, Any], root: Path, journal: Journal
    ) -> list[str]:
        """Check the step's contract fields before craft, its locators and its verified items after craft; a refusal is raised unless every item is supported."""
        warnings: list[str] = []
        for field in _declared_fields(step):
            if field.name not in values:
                continue
            if field.contract == "message":
                self._refuse_malformed_messages(field, values[field.name])
            if field.contract is not None:
                declared = [
                    str(path)
                    for path in values.get(TEST_FILES)
                    or journal.latest_value("oracle", TEST_FILES)
                    or []
                ]
                outcome = self._contracts.check(
                    field, values[field.name], root, declared
                )
                warnings += self._apply(field, outcome, values)
                if field.contract == "law":
                    warnings += self._law_notices(values[field.name])
            if field.locator_ids:
                outcome = self._contracts.check_locators(
                    field, values[field.name], root
                )
                warnings += self._apply(field, outcome, values)
            for reference in field.verifies:
                warnings += self._verify(step, field, reference, journal, root, values)
        return warnings

    def _refuse_malformed_messages(self, field: Field, items: list[str]) -> None:
        """A message line not in the form MSG id | input | what | why | how | test=TEST_ID is refused with its own fault, so its repair names the placeholder line."""
        malformed = MessageItem.malformed(items, self._floors.none_reason)
        if malformed:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"'{field.name}' has {len(malformed)} item(s) not in the form MSG id, input, what, why, how and test: {'; '.join(malformed)}",
                rejected=malformed,
                fault=Fault.NOT_IN_FORM,
            )

    @staticmethod
    def _law_notices(items: list[str]) -> list[str]:
        """The could-not-verify notice of each recorded law: no tool here can check that a law's generator generates."""
        notices: list[str] = []
        for item in items:
            try:
                notice = LawItem.parse(
                    item, LengthFloors.NONE.none_reason
                ).could_not_verify_notice()
            except ValueError:
                continue
            if notice is not None:
                notices.append(notice)
        return notices

    @staticmethod
    def _apply(
        field: Field, outcome: ContractOutcome, values: dict[str, Any]
    ) -> list[str]:
        if outcome.problems:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"'{field.name}' has {len(outcome.problems)} item(s) the change does not support: "
                + "; ".join(outcome.problems),
                fault=Fault.COMMAND,
            )
        return list(outcome.warnings)

    def _verify(
        self,
        step: StepSpec,
        field: Field,
        reference: tuple[str, str],
        journal: Journal,
        root: Path,
        values: dict[str, Any],
    ) -> list[str]:
        source_step, source_field = reference
        declared = self._schema.find(source_step)
        contract_field = (
            None if declared is None else _declared_field(declared, source_field)
        )
        if contract_field is None or contract_field.contract is None:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"'{field.name}' verifies '{source_step}.{source_field}', which is no contract field",
                fault=Fault.SYNTAX,
            )
        items = journal.latest_value(source_step, source_field) or []
        tests = journal.latest_value("oracle", TEST_FILES) or []
        outcome = self._contracts.verify(
            contract_field.contract,
            items,
            root,
            generated=contract_field.generated,
            tests=[str(path) for path in tests],
        )
        if outcome.problems:
            raise Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"the committed change does not support '{source_step}.{source_field}': "
                + "; ".join(outcome.problems),
                why="items recorded before craft are verified against the committed change after craft; a witness, generator or test that the change does not contain is refused",
                how=(
                    f"correct the item in '{source_step}' and record it again (the latest revision wins), "
                    f"then record '{step.id}' again; the state is shown by "
                    + self._how.command("status", *self._how.run_args())
                ),
                field=field.name,
                fault=Fault.COMMAND,
            )
        return list(outcome.warnings)

    def _run_cases(
        self, step: StepSpec, values: dict[str, Any], root: Path, journal: Journal
    ) -> list[str]:
        """Run every case on the candidate and on the pre-feature tree; the record is refused unless each case holds, proves the change its kind names, and any artifact it names is defined by the committed change."""
        warnings: list[str] = []
        for field in _declared_fields(step):
            if field.kind is not FieldKind.CASES or field.name not in values:
                continue
            specs = field.parse_cases(values[field.name])
            predictions = self._predictions(step, field, specs, journal, values)
            for spec in specs:
                if spec.expectation.artifact is None:
                    continue
                outcome = self._contracts.artifact(spec.expectation.artifact, root)
                if outcome.problems:
                    raise field.refuse(
                        RefusalId.CHECK_FAILED,
                        f"case '{spec.identifier}': " + "; ".join(outcome.problems),
                        fault=Fault.COMMAND,
                    )
                warnings += list(outcome.warnings)
            results = self._differential.judge(
                specs,
                root,
                [
                    str(path)
                    for path in journal.latest_value("oracle", TEST_FILES) or []
                ],
            )
            failing = [result for result in results if not result.held]
            if failing:
                raise field.refuse_cases(failing)
            unproven = [
                (result, reason)
                for result in results
                if (reason := result.refusal()) is not None
            ]
            if unproven:
                raise field.refuse_unproven(unproven)
            values[field.name] = [
                self._stored(spec, result, predictions)
                for spec, result in zip(specs, results, strict=True)
            ]
            warnings += self._unverified_warnings(field, results)
        return warnings

    def _predictions(
        self,
        step: StepSpec,
        field: Field,
        specs: list[CaseSpec],
        journal: Journal,
        values: dict[str, Any],
    ) -> dict[str, str]:
        """The outcomes the oracle predicted before any code existed; each must name a case of this record."""
        if field.predicted_by is None:
            return {}
        available, items = self._reference(step, journal, values, field.predicted_by)
        if not available:
            raise self._missing_reference(step, field, field.predicted_by)
        predictions: dict[str, str] = {}
        for text in items:
            try:
                prediction = Prediction.parse(str(text))
            except ValueError as error:
                raise field.refuse(
                    RefusalId.PART_INVALID,
                    f"prediction '{text}' is not valid: {error}",
                    fault=Fault.SYNTAX,
                ) from None
            predictions[prediction.identifier] = prediction.status
        known = {spec.identifier for spec in specs}
        unknown = sorted(set(predictions) - known)
        if unknown:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"prediction(s) {', '.join(unknown)} name no case of this record",
                fault=Fault.COVERAGE,
            )
        return predictions

    @staticmethod
    def _stored(
        spec: CaseSpec, result: CaseResult, predictions: dict[str, str]
    ) -> dict[str, object]:
        value = result.as_value()
        if spec.expectation.artifact is not None:
            value["artifact"] = spec.expectation.artifact
        if spec.identifier in predictions:
            value["predicted"] = predictions[spec.identifier]
        return value

    @staticmethod
    def _unverified_warnings(field: Field, results: list[CaseResult]) -> list[str]:
        unverified = [result for result in results if result.unverified_reason()]
        if not unverified:
            return []
        ids = ", ".join(result.identifier for result in unverified)
        reason = unverified[0].unverified_reason()
        return [
            f"'{field.name}': cannot verify {ids} against the pre-feature tree or its trace: "
            f"{reason}; these cases are recorded as could-not-verify, not as holding or differing"
        ]

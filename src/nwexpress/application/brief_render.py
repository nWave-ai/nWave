"""Renders the brief documents from the journal: the summary, the decisions taken, the trace of paths, and one step.

The express sections (coverage, definition of done, exploration, owner questions, change facts, review lines, claims,
prereview, law notices, typesafe) are rendered here, and the document frame is nwcore's: the title, the kit line, the
revision label, the step headings and the single render point. Every line keeps its order and its bytes.
"""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING, Any

from nwcore.domain.documents.brief_frame import (
    decisions_document,
    summary_document,
    trace_document,
)
from nwcore.domain.documents.brief_step import BriefStep
from nwexpress.application.change_facts import ChangeFacts
from nwexpress.application.coverage_brief import CoverageBrief
from nwexpress.application.definition_of_done import DefinitionOfDone
from nwexpress.application.exploration_brief import ExplorationBrief
from nwexpress.application.handoff_claims import ClaimsReport, HandoffClaims
from nwexpress.application.owner_questions import OwnerQuestions
from nwexpress.application.review_lines import summary_lines
from nwexpress.domain import prereview
from nwexpress.domain.baseline import Baseline
from nwexpress.domain.kit import KitState, UnknownKit
from nwexpress.domain.law_item import LawItem
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.recorded_run_counts import RecordedRunCounts


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.domain.documents.document_inputs import DocumentInputs
    from nwcore.domain.journal.journal import Journal
    from nwcore.domain.journal.record import Record
    from nwcore.mode import Mode, StepSpec
    from nwcore.review.review_log import ReviewLog
    from nwexpress.domain.field import Field
    from nwexpress.infrastructure.candidate_reader import CheckoutAnswers


DECISION_TOKENS = frozenset({"decision", "decisions", "reason"})
UPSTREAM_STALE = "an earlier step was recorded again after it; record it again or say why it still holds"


class Briefer:
    def __init__(  # noqa: PLR0913 - each argument is one declared input of the briefer
        self,
        workflow: Mode,
        baseline: Baseline | None,
        kit: KitState | None,
        inputs: DocumentInputs[ReviewLog],
        *,
        review_derives: bool,
        reads: CheckoutAnswers,
    ) -> None:
        self._workflow = workflow
        self._schema = workflow
        self._kit = UnknownKit() if kit is None else kit
        self._baseline = baseline or Baseline.unavailable(
            "the briefer was given no baseline"
        )
        self._inputs = inputs
        self._review = inputs.findings
        self._review_derives = review_derives
        self._reads = reads

    def render(self, kind: str) -> str:
        journal = self._inputs.journal
        if kind == "summary":
            return self._summary(journal)
        if kind == "decisions":
            return self._decisions(journal)
        return self._trace(journal)

    def _summary(self, journal: Journal) -> str:
        from nwcore.mode import FieldKind

        leading: list[str] = []
        if not self._schema.declares(FieldKind.TYPESAFE):
            leading += [
                "- typesafe: not recorded: this workspace's schema has no typesafe field, so Jev outcomes of its steps are not shown",
                "",
            ]
        leading += CoverageBrief(self._schema, self._inputs).lines()
        leading += DefinitionOfDone(self._schema, self._inputs).lines()
        leading += ExplorationBrief(self._schema, self._inputs).lines()
        leading += OwnerQuestions(self._schema, self._inputs).lines()
        leading += ChangeFacts(self._baseline, self._reads).lines()
        leading += summary_lines(self._review, self._review_derives)
        stale = self._stale(journal)
        claims = HandoffClaims(
            self._baseline,
            mapped=[
                str(item) for item in journal.latest_value("oracle", "mapping") or []
            ],
            declared=[
                str(path) for path in journal.latest_value("oracle", "tests") or []
            ],
            runs=self._recorded_runs(journal),
            commits=self._commits(),
        )
        checked: list[ClaimsReport] = []
        steps: list[BriefStep] = []
        for record in self._current(journal):
            step = self._step(record)
            body = self._values(
                step, record, decisions_only=False, claims=claims, checked=checked
            )
            steps.append(self._brief_step(step, record, stale, body))
        return summary_document(
            "# nwexpress summary",
            self._kit.describe(),
            [*leading, *self._claims_line(checked)],
            steps,
        )

    def _decisions(self, journal: Journal) -> str:
        stale = self._stale(journal)
        steps: list[BriefStep] = []
        for record in self._current(journal):
            step = self._step(record)
            entries = self._values(step, record, decisions_only=True)
            if entries:
                steps.append(self._brief_step(step, record, stale, entries))
        return decisions_document("# nwexpress decisions", self._kit.describe(), steps)

    def _stale(self, journal: Journal) -> dict[str, str]:
        """Recorded steps whose values may no longer hold: an earlier step was recorded again after them."""
        from nwcore.handoff import HandoffView

        return dict.fromkeys(
            HandoffView.fold(self._workflow, None, journal.records).stale(),
            UPSTREAM_STALE,
        )

    def _recorded_runs(self, journal: Journal) -> tuple[Mapping[str, int], ...]:
        """The counts of every test run the journal records, one mapping for each recorded field value."""
        return tuple(
            RecordedRunCounts.of(value)
            for record in journal.records
            for value in record.values.values()
            if isinstance(value, dict)
        )

    def _commits(self) -> tuple[str, ...]:
        """The commits a summary may name: the base commit and the commit of the frozen candidate."""
        frozen = self._review.latest_packet
        named = [self._baseline.sha] if self._baseline.sha else []
        if frozen is not None and frozen.candidate.split():
            named.append(frozen.candidate.split()[0])
        return tuple(named)

    @staticmethod
    def _brief_step(
        step: StepSpec,
        record: Record,
        stale: dict[str, str],
        body: list[str],
    ) -> BriefStep:
        return BriefStep(
            seq=record.seq,
            step_id=step.id,
            title=step.title,
            revision=record.revision,
            stale_cause=stale.get(record.step),
            body=tuple(body),
        )

    @staticmethod
    def _current(journal: Journal) -> tuple[Record, ...]:
        """The latest revision of each step: a superseded statement is not shown as if it still held."""
        return tuple(
            record
            for record in journal.records
            if record.revision == journal.revisions(record.step)
        )

    def _trace(self, journal: Journal) -> str:
        from nwcore.mode import FieldKind

        body: list[str] = []
        for record in journal.records:
            step = self._step(record)
            for field in step.fields:
                if field.kind is FieldKind.PATHS and field.name in record.values:
                    for path in record.values[field.name]:
                        body.append(
                            f"- {step.id} (revision {record.revision}) `{field.name}`: {path}"
                            f"{self._absence_note(path, record.revision)}"
                        )
        return trace_document("# nwexpress trace", self._kit.describe(), body)

    def _absence_note(self, path: str, revision: int) -> str:
        """Says when a cited path is not present: a run's output is written in the run's tree and removed when the step
        is recorded, so the journal record of the revision, not the file, is the evidence. The shell declares which cited
        paths are present, and a path it did not find present is absent."""
        if path in self._inputs.facts:
            return ""
        return (
            f" (not present now: a run's output, written in the run's tree and removed when the step is recorded;"
            f" the journal record of revision {revision} holds its values)"
        )

    def _step(self, record: Record) -> StepSpec:
        step = self._schema.find(record.step)
        if step is None:
            raise ValueError(
                f"the journal holds step '{record.step}', which the schema does not declare"
            )
        return step

    def _values(
        self,
        step: StepSpec,
        record: Record,
        *,
        decisions_only: bool,
        claims: HandoffClaims | None = None,
        checked: list[ClaimsReport] | None = None,
    ) -> list[str]:
        lines: list[str] = []
        for field in step.fields:
            if field.name not in record.values:
                continue
            if decisions_only and not self._is_decision(field.name):
                continue
            if field.checked_claims and claims is not None and checked is not None:
                lines += self._claim_lines(
                    field, str(record.values[field.name]), claims, checked
                )
                continue
            lines += self._field_lines(field, record.values[field.name])
        if not decisions_only and prereview.KEY in record.values:
            lines += prereview.lines(record.values[prereview.KEY])
        return lines

    @staticmethod
    def _claim_lines(
        field: Field, text: str, claims: HandoffClaims, checked: list[ClaimsReport]
    ) -> list[str]:
        """A checked text shows only the sentences the diff backs; when git cannot read the change, it shows them as not verified."""
        report = claims.judge(text)
        checked.append(report)
        if not report.verified:
            return [
                f"- **{field.name}** (not verified against the diff: {report.reason}):",
                *(f"  - {sentence}" for sentence in claims.split(text)),
            ]
        return [
            f"- **{field.name}** (sentences the diff backs):",
            *(f"  - {sentence}" for sentence in report.backed),
        ]

    @staticmethod
    def _claims_line(reports: list[ClaimsReport]) -> list[str]:
        """The result of the handoff claims check as one status line, with no reason text; nothing when no summary was checked."""
        if not reports:
            return []
        for report in reports:
            if not report.verified:
                return [
                    f"- handoff claims: not verified against the diff: {report.reason}"
                ]
        checked = sum(len(report.backed) + len(report.not_backed) for report in reports)
        left_out = sum(len(report.not_backed) for report in reports)
        if left_out == 0:
            return [
                f"- handoff claims: all {checked} checked sentences are backed by the diff"
            ]
        return [
            f"- handoff claims: {left_out} of {checked} checked sentences are not backed by the diff and are left out of the summary"
        ]

    @staticmethod
    def _receipt_lines(receipts: list[dict[str, Any]]) -> list[str]:
        return [
            f"  - {receipt['commit'][:12]} ({receipt['subject']}): before exit {receipt['before']['exit_code']}, after exit {receipt['after']['exit_code']}"
            for receipt in receipts
        ]

    @staticmethod
    def _field_lines(field: Field, value: Any) -> list[str]:
        from nwcore.mode import FieldKind

        if field.kind is FieldKind.COMMAND:
            if "commits" in value:
                return [
                    f"- **{field.name}**: the check ran on the parent and on each refactor commit",
                    *Briefer._receipt_lines(value["commits"]),
                ]
            command = shlex.join(value["argv"])
            lines = [
                f"- **{field.name}**: `{command}` exited {value['exit_code']} in {value['duration_s']}s"
            ]
            if "failing" in value:
                lines.append(
                    f"  - failing on the pre-feature tree ({len(value['failing'])}): {', '.join(value['failing'])}"
                )
            if "fallback" in value:
                lines.append(
                    f"  - the declared checker could not start ({value['fallback']['primary_problem']}); "
                    f"the fallback '{value['fallback']['used']}' ran instead and is the checker recorded here"
                )
            if "tests" in value:
                lines += Briefer._test_lines(value["tests"])
            if value["output_tail"]:
                lines += [
                    "  ```text",
                    *(f"  {line}" for line in value["output_tail"]),
                    "  ```",
                ]
            return lines
        if field.kind is FieldKind.CASES:
            lines = [
                f"- **{field.name}** (self-probe: run by the executor, not an independent review):"
            ]
            for case in value:
                verdict = "held" if case["held"] else "NOT HELD"
                lines.append(
                    f"  - {case['id']}: {verdict}; expected {case['expect']}; observed {case['observed']}; {case.get('differential', 'pre-feature not recorded')}"
                )
            return lines
        if field.kind.is_multi:
            lines = [f"- **{field.name}**:"]
            for item in value:
                lines.append(f"  - {item}")
                if field.contract == "law":
                    lines += [f"    - {notice}" for notice in Briefer._law_notice(item)]
            return lines
        return [f"- **{field.name}**: {value}"]

    @staticmethod
    def _law_notice(item: str) -> list[str]:
        """The could-not-verify notice of a recorded law, beside it in the brief; a law that states none has no notice."""
        try:
            notice = LawItem.parse(
                item, LengthFloors.NONE.none_reason
            ).could_not_verify_notice()
        except ValueError:
            return []
        return [] if notice is None else [notice]

    @staticmethod
    def _test_lines(tests: dict[str, Any]) -> list[str]:
        """The counts and timings the tool read from the report this command declares: never typed by the executor."""
        counted = ", ".join(
            f"{number} {word}" for word, number in tests["counts"].items()
        )
        lines = [f"  - tests (read from the run): {counted} in {tests['seconds']:.2f}s"]
        lines += [
            f"  - slowest: {item['seconds']:.2f}s {item['phase']} {item['test']}"
            for item in tests["slowest"]
        ]
        return lines

    @staticmethod
    def _is_decision(name: str) -> bool:
        return any(token in DECISION_TOKENS for token in name.split("_"))

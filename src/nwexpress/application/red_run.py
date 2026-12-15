"""Observes the RED command on the pre-feature tree and accepts it only through the report the command writes.

The tool, not the executor, runs the oracle's declared tests against the code that existed before the change: the
pre-feature tree exported at init, with the declared test files copied over it; a declared file that holds every mapped name
runs from the base instead when the change touches no other path (see RedTree). The report is removed before the run
and read after it. A RED is accepted when every mapped test is reported failed; each other reading is refused with
what, why and how: no report (a compile error, a missing tool or a setup stop), an unreadable report, a mapped test
absent from the report, a mapped name that selects more than one case, a mapped test that errored, or a mapped test
that did not fail. The RED run writes its report on the pre-feature tree, not in the repository, so once the RED is
accepted the report is kept under the workspace and placed at the repository results path when nothing is there; a missing, empty, unreadable or failure-free results file is refused, and its how line says to remove it and record the oracle again.
"""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.rigor.command_bound_limit import CommandBoundLimit
from nwcore.junit.read_report import ReadReport
from nwcore.junit.red_kind import RedKind
from nwcore.junit.red_verdict import judge
from nwcore.junit.refused import Refused
from nwcore.junit.report_status import ReportStatus
from nwcore.junit.results_file import judge_results
from nwcore.junit.results_kind import ResultsKind
from nwcore.junit.results_problem import ResultsProblem
from nwcore.junit.test_name import TestName
from nwcore.junit.test_run import TestRun
from nwexpress.application.red_tree import RedTree
from nwexpress.domain.baseline import Baseline
from nwexpress.domain.declared_path import DeclaredPath
from nwexpress.domain.fault import Fault
from nwexpress.domain.field import Field
from nwexpress.domain.output_limits import OutputLimits
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.command_runner import CommandRunner
from nwexpress.infrastructure.report_file import ReportFile
from nwexpress.infrastructure.workspace import Workspace


if TYPE_CHECKING:
    from collections.abc import Callable


def _prior(modified: str | None, started: str) -> str:
    """What is established of a results file this RED run did not place. When its own modification time, UTC to the second, is
    before the run's start on the same clock, that time and the start; otherwise only that the file was there when the report was placed."""
    if modified is not None and modified < started:
        return (
            f"was last modified at {modified}, before this RED run started at {started}"
        )
    return "was there when this RED run placed its report"


class RedRun:
    def __init__(
        self,
        runner: CommandRunner,
        workspace: Workspace,
        baseline: Baseline,
        limit: CommandBoundLimit,
        clock: Callable[[], str],
    ) -> None:
        self._runner = runner
        self._workspace = workspace
        self._baseline = baseline
        self._limit = limit
        self._clock = clock

    def observe(
        self,
        field: Field,
        argv: list[str],
        root: Path,
        expected: list[str],
        report: str,
        declared: list[str],
        timeout_s: int,
    ) -> dict[str, object]:
        reason = self._baseline.unverifiable_for(root)
        if reason is not None:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"'{field.name}' cannot run on the pre-feature tree: {reason}",
                fault=Fault.COMMAND,
            )
        # A declared test file that already holds every mapped name on the base commit is run from the base: the red
        # of a fix that only repairs a stale test is that base version failing on the pre-feature tree (owner amendment,
        # 5 Dec 2026). Any other declared file is copied over the tree, so its tests run against the pre-feature code.
        with RedTree(self._baseline, self._workspace.directory).built(
            root, declared, expected, decision=self._workspace.decision_directory
        ) as tree:
            return self._run_in(field, argv, tree, root, report, expected, timeout_s)

    def _run_in(  # noqa: PLR0913, PLR0917
        self,
        field: Field,
        argv: list[str],
        tree: Path,
        root: Path,
        report: str,
        expected: list[str],
        timeout_s: int,
    ) -> dict[str, object]:
        started = self._clock()
        ReportFile.remove(tree, report)
        outcome = self._runner.run(argv, tree, timeout_s=timeout_s)
        field.check_outcome(outcome, limit=self._limit)
        written = ReportFile.read(tree, report)
        mapped = tuple(TestName.of(item) for item in expected)
        verdict = judge(
            written,
            mapped,
            command_failed=outcome.exit_code not in (0, None),
        )
        if isinstance(verdict, Refused):
            raise self._refusal(field, report, verdict, outcome.exit_code, tree)
        kept = ReportFile.keep(
            tree,
            report,
            self._workspace.directory / "output",
            f"{field.name}.report.xml",
        )
        placed = self._place(field, kept, root, report)
        prior = (
            None if placed else _prior(ReportFile.modified_at(root, report), started)
        )
        self._check_results(field, root, report, mapped, prior)
        cases = written.cases if isinstance(written, ReadReport) else ()
        value: dict[str, object] = dict(outcome.as_value(OutputLimits.SLOWEST_KEPT))
        value["tests"] = TestRun.of(cases, OutputLimits.SLOWEST_KEPT).as_value()
        value["failing"] = list(verdict.failing)
        value["evidence"] = [
            {
                "test": item.name,
                "case": item.case,
                "status": item.status,
                "kind": item.kind,
                "message": item.message,
            }
            for item in verdict.evidence
        ]
        value["errors"] = [
            case.name for case in cases if case.status == ReportStatus.ERRORED
        ]
        value["pre_feature_sha"] = self._baseline.sha
        return value

    @staticmethod
    def _place(field: Field, kept: Path, root: Path, report: str) -> bool:
        """Places the kept copy of the report at the results path when nothing is there; an OS error is one refusal naming it."""
        try:
            return ReportFile.place_if_absent(kept, root, report)
        except OSError as error:
            raise Refusal(
                refusal_id=RefusalId.WRITE_FAILED,
                what=f"'{field.name}' cannot place the RED report at '{report}': {error}",
                why="the RED run passed and its report is the proof the commit carries; the tool writes it only into a folder it reaches without following a link, and only when nothing is at the path; no file was written",
                how=f"make every folder on the path of '{report}' a plain folder inside the delivery, and writable, or name another results path, then record this step again",
                field=field.name,
                fault=Fault.COMMAND,
            ) from None

    def _check_results(
        self,
        field: Field,
        root: Path,
        report: str,
        mapped: tuple[TestName, ...],
        prior: str | None,
    ) -> None:
        """The repository results file, read after the RED run, must hold a report in which every mapped test failed. prior says what
        is established of a file this run did not place, and is None when this run placed the report."""
        try:
            data = ReportFile.bytes_of(root, report)
        except OSError as error:
            problem = ResultsProblem(
                ResultsKind.UNREADABLE, f"the file cannot be read: {error}"
            )
        else:
            problem = judge_results(data, mapped)
        if problem is not None:
            raise self._results_refusal(field, report, problem, root, prior)

    @staticmethod
    def _results_refusal(
        field: Field,
        report: str,
        problem: ResultsProblem,
        root: Path,
        prior: str | None,
    ) -> Refusal:
        target = root / DeclaredPath.parse(report).text
        how = (
            f"remove the results file with rm -- {shlex.quote(str(target))}, then record the oracle again with the same command: the "
            "tool places the RED report the run kept at that path, and never overwrites a file there. The results file "
            "is the one the record declares; it is never the repository's root evidence/ folder, which other deliveries own"
        )
        if problem.kind == ResultsKind.MISSING:
            what = f"'{field.name}' names the results file '{report}', which is not in the repository"
        elif problem.kind == ResultsKind.EMPTY:
            what = f"'{field.name}' names the results file '{report}', which holds {problem.cause}"
        elif problem.kind == ResultsKind.UNREADABLE:
            what = f"'{field.name}' names the results file '{report}', which is not a readable report: {problem.cause}"
        else:
            what = f"'{field.name}' names the results file '{report}', which holds no failing mapped test: {problem.cause}"
        if problem.kind == ResultsKind.NO_FAILURE and prior is not None:
            why = (
                "a RED report with no failing mapped test is not a RED, and the commit must carry the report that shows each mapped "
                f"test failed; the file already at that path {prior}, so this run did not write it, and it is judged instead of this run's report"
            )
        elif problem.kind == ResultsKind.NO_FAILURE:
            why = "a RED report with no failing mapped test is not a RED, and the commit must carry the report that shows each mapped test failed"
        else:
            why = "the RED run wrote its report on the pre-feature tree, not in the repository, so the results file is the only copy the commit carries of the proof that the mapped tests failed; a file that is not that report proves nothing"
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=what,
            why=why,
            how=how,
            field=field.name,
            fault=Fault.COMMAND,
        )

    def _refusal(
        self,
        field: Field,
        report: str,
        verdict: Refused,
        exit_code: int | None,
        where: Path,
    ) -> Refusal:
        names = ", ".join(verdict.names)
        if verdict.kind == RedKind.NO_REPORT:
            return field.no_report(report, where.resolve(), exit_code, copied=True)
        if verdict.kind == RedKind.UNREADABLE:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"'{field.name}' wrote '{report}', which is not a readable report: {verdict.cause}",
                why="only a report of the test run can show which tests failed, so an unreadable one proves nothing",
                how=f"make the command write a well-formed JUnit XML report at '{report}'",
                field=field.name,
                fault=Fault.COMMAND,
            )
        if verdict.kind == RedKind.MISMATCH:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"mapped test(s) {names} name a qualifier that no case of that test in the report carries: {verdict.cause}",
                why="a case of another qualifier is another test, so a RED on it proves nothing about the test the mapping names",
                how="map the test to the qualified name its case has in the report (the module, class or suite, two colons, then the name), or correct the mapping to the test it means; then record the oracle again",
                field=field.name,
                fault=Fault.COMMAND,
            )
        if verdict.kind == RedKind.AMBIGUOUS:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"mapped test(s) {names} each select more than one case of the report: {verdict.cause}",
                why="when the selected cases differ in outcome, the verdict would rest on whichever one the name reached, so no verdict is given",
                how="map each test to the full name of its case as the report writes it (the module, class or suite, two colons, then the name, and any parameters), then record the oracle again",
                field=field.name,
                fault=Fault.COMMAND,
            )
        if verdict.kind == RedKind.ABSENT:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"test(s) {names} absent from the report '{report}': they did not run",
                why="a test the report does not name did not run, so it shows no change of behaviour",
                how="make the test run and appear in the report, or correct the mapping to the name the test has",
                field=field.name,
                fault=Fault.COMMAND,
            )
        if verdict.kind == RedKind.ERRORED:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"test(s) {names} errored in setup, before their assertion ran: {verdict.cause}",
                why="a setup error proves no behaviour; only a test that fails on its own assertion shows the change",
                how="fix the setup the message names so that the test reaches its assertion",
                field=field.name,
                fault=Fault.COMMAND,
            )
        if verdict.kind == RedKind.UNVERIFIED:
            return Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"could not verify test(s) {names}: the command failed, yet the report gives neither a failure nor an error element for them",
                why="a failed command whose report says nothing about a test cannot show that the test failed, so the RED is not stated as checked",
                how="make the command report each mapped test with its failure element, or correct the mapping; then record the oracle again",
                field=field.name,
                fault=Fault.COMMAND,
            )
        return Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"test(s) {names} did not fail on the pre-feature tree",
            why="a test that passes there, or that is absent, proves no change of behaviour",
            how="make the test assert the promised outcome so that it fails on the pre-feature tree",
            field=field.name,
            fault=Fault.COMMAND,
        )

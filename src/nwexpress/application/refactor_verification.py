"""The named checks of the refactor schema: a field that declares verify = NAME is checked by the method NAME selects here.

Each check reads the values of its own step and the journal of the steps recorded before it, and refuses with WHAT,
WHY and HOW through the field. The equivalence step is judged on the base commit the workspace recorded at init and on
the base report the executor wrote; the arrival document is judged on the base commit; craft is judged on the green
report it wrote, which must hold every chosen test passed, and on the deviation table the equivalence step recorded.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

from nwcore.adapters.lane.lane_range import GitRefs
from nwcore.domain.lane.git_diff_error import GitDiffError
from nwcore.domain.lane.trunk_undetermined import TrunkUndetermined
from nwcore.junit.no_report import NoReport
from nwcore.junit.unreadable_report import UnreadableReport
from nwexpress.domain.base_results import unpassed_chosen_tests
from nwexpress.domain.declared_path import DeclaredPath
from nwexpress.domain.declared_test import DeclaredTest
from nwexpress.domain.deviation_table import DeviationTable
from nwexpress.domain.fault import Fault
from nwexpress.domain.file_location import FileLocation
from nwexpress.domain.named_replacement import NamedReplacement
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.trunk_change import TrunkChange
from nwexpress.domain.trunk_moved import MalformedTrunkMoved, TrunkMoved
from nwexpress.domain.trunk_split import module_of, split_unpassed
from nwexpress.infrastructure import trunk_changes
from nwexpress.infrastructure.configured_trunk import configured_trunk_or_undetermined
from nwexpress.infrastructure.prefeature_tree import (
    candidate_files_named,
    file_at,
    materialized_tree,
    tracked_paths,
)
from nwexpress.infrastructure.report_file import ReportFile


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal
    from nwcore.junit.report_outcome import ReportOutcome
    from nwexpress.domain.baseline import Baseline
    from nwexpress.domain.candidate_file import CandidateFile
    from nwexpress.domain.field import Field
    from nwexpress.infrastructure.command_runner import CommandRunner


EQUIVALENCE = "equivalence"
TRUNK_MOVED = "trunk_moved"
CHOSEN_TEST_FILES = "chosen_test_files"
# The folder, in the workspace, where the trunk tip is exported for the surviving chosen tests; removed when that run ends.
TRUNK_TIP_FOLDER = "trunk-tip"
# A commit named by its leading characters: git's own short form is seven characters, and fewer are ambiguous.
MINIMUM_COMMIT_PREFIX = 7
# The commit a named replacement must be in: the lane's HEAD, where the candidate's green run sits (the trunk it composes included).
REPLACEMENT_REVISION = "HEAD"


def _names_module(classname: str, module: str) -> bool:
    """A report names a module when its classname is the module itself or a class inside it (module.Class)."""
    return classname == module or classname.startswith(module + ".")


def _absent_green_paths(named_files: list[CandidateFile]) -> list[str]:
    """The path arguments of the green command that name a file under the candidate root which the trunk-tip export lacks. The
    caller reads the facts (each argument that names a candidate file under the root, and whether the export holds it); a file outside
    the candidate root is not listed, so it passes unchanged."""
    return [named.path for named in named_files if not named.in_export]


def _held_note(unpassed: tuple[str, ...], cases: list[Any]) -> str:
    """For each chosen test the trunk-tip report does not show passing: the full names the report holds for its test name, so a test
    the run reported under another module name is named with that name. An absolute path the run was given can shift these names;
    the chosen test is then refused loudly, never left out. HOW: give the test file as a relative path inside the repository, or set
    the green command's rootdir by the project's own means, then record craft again."""
    notes = []
    for name in unpassed:
        leaf = name.rsplit("::", 1)[-1]
        held = sorted({case.full_name for case in cases if case.name == leaf})
        notes.append(
            f"{name} is held by the report as {', '.join(held) if held else 'no case of that name'}"
        )
    return "; the trunk-tip report: " + "; ".join(notes)


def _run_output_note(output: str, output_tail: tuple[str, ...], argv: list[str]) -> str:
    """What the trunk-tip run printed that names a green-command path: the output lines that contain one of the arguments, or
    else the last lines it printed. A path the trunk tip lacks makes the run fail, so its output is the refusal's evidence."""
    paths = [argument for argument in argv[1:] if not argument.startswith("-")]
    named = [
        line.strip()
        for line in output.splitlines()
        if any(path in line for path in paths)
    ]
    shown = named or list(output_tail)
    if not shown:
        return ""
    return "; the trunk-tip run printed: " + " | ".join(shown)


def _refuse_report_outside_export(
    field: Field, declared: str, leaves_export: bool
) -> None:
    """The declared report path must lie inside the export. It is refused unless it is relative, names no parent, and passes through
    no link: a path that leaves the export, or goes through a link, would let the removal before the run delete a file outside the
    export. The caller reads whether the path leaves the export or passes a link; this decision reads no file."""
    parts = PurePosixPath(declared).parts
    escapes = PurePosixPath(declared).is_absolute() or ".." in parts or not parts
    if escapes or leaves_export:
        raise Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"the declared report path '{declared}' leaves the trunk-tip export or passes through a link, so it cannot be removed before the run",
            why="the report is removed before the trunk-tip run, and a path that leaves the export or goes through a link would delete a file outside it",
            how="declare the report path inside the project folder, with no link on the way, in the results field, then record craft again",
            field=field.name,
            rejected=(declared,),
            fault=Fault.VALUE,
        )


def _replacement_refusal(
    field: Field, replacement: str, *, what: str, why: str, how: str
) -> Refusal:
    """The refusal of a named replacement the head does not hold: WHAT, WHY and HOW, naming the replacement."""
    return Refusal(
        refusal_id=RefusalId.CHECK_FAILED,
        what=what,
        why=why,
        how=how,
        field=field.name,
        rejected=(replacement,),
        fault=Fault.VALUE,
    )


def _reported(field: Field, root: Path, declared: str, owner: str) -> ReportOutcome:
    """The JUnit report a declared path names: it must lead inside the project root, exist and be a report.

    One place for every report a verification reads. A path that leads outside the root is refused before any read.
    """
    if ReportFile.locate(root, declared) is FileLocation.OUTSIDE:
        raise field.refuse(
            RefusalId.CHECK_FAILED,
            f"{owner} leads outside the project root, which is not allowed: '{declared}'",
            rejected=(declared,),
        )
    outcome = ReportFile.read(root, declared)
    if isinstance(outcome, NoReport):
        raise field.refuse(
            RefusalId.INPUT_UNREADABLE,
            f"{owner} cannot be read: no file at '{declared}'",
        )
    if isinstance(outcome, UnreadableReport):
        raise field.refuse(
            RefusalId.INPUT_UNREADABLE,
            f"{owner} is not a JUnit report: {outcome.reason}",
        )
    return outcome


class RefactorVerification:
    """Runs the verification a field names; the baseline is the base commit the workspace recorded at init."""

    def __init__(
        self,
        baseline: Baseline,
        runner: CommandRunner,
        workspace_dir: Path,
        home: Path,
    ) -> None:
        self._baseline = baseline
        self._runner = runner
        self._workspace_dir = workspace_dir
        self._home = home

    def check(
        self,
        field: Field,
        values: dict[str, Any],
        journal: Journal,
        root: Path,
        argv: list[str] | None = None,
    ) -> list[str]:
        match field.verify:
            case "base-commit":
                self._base_commit(field, values)
            case "base-green":
                self._base_green(field, values, root)
            case "chosen-green":
                return self._chosen_green(field, values, journal, root, argv)
            case "deviation-table":
                self._deviation_table(field, values)
            case "base-tree":
                self._base_tree(field, values)
            case "design-without-document":
                self._design_without_document(field, values)
            case "trunk-moved-verified":
                self._trunk_moved_verified(field, journal)
            case "architecture-tests":
                self._architecture_tests(field, values, root)
            case "chosen-test-files":
                self._chosen_test_files(field, values)
            case _:
                raise ValueError(f"field '{field.name}' names no verification")
        return []

    def _base_commit(self, field: Field, values: dict[str, Any]) -> None:
        """The recorded base commit is the commit the workspace was started from, named by at least its short prefix."""
        if not self._baseline.is_available:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"the base commit is unavailable, so '{field.name}' cannot be compared with it: {self._baseline.reason}",
            )
        given = str(values.get(field.name) or "")
        sha = self._baseline.sha or ""
        if len(given) < MINIMUM_COMMIT_PREFIX or not sha.startswith(given):
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"'{given}' is not the base commit this workspace was started from, {sha}",
                rejected=(given,),
            )

    def _base_green(self, field: Field, values: dict[str, Any], root: Path) -> None:
        """Every chosen test is in the base report and passed there; a missing or unreadable report refuses."""
        report = values.get(field.name)
        if not report:
            raise field.refuse_missing()
        chosen = [str(name) for name in values.get("chosen_tests") or []]
        self._every_chosen_passed(field, report, chosen, root, "the base")

    def _chosen_test_files(self, field: Field, values: dict[str, Any]) -> None:
        """Each entry is 'TEST_ID = PATH': the test is one chosen test, given once; its path exists at the base commit, its module holds the test's CLASSNAME, and the file at the base commit mentions the test's NAME, so a data file cannot stand for a test."""
        entries = [str(entry) for entry in values.get(field.name) or []]
        if not entries:
            return
        chosen = {str(name) for name in values.get("chosen_tests") or []}
        tracked = tracked_paths(self._baseline)
        seen: set[str] = set()
        for entry in entries:
            try:
                declared = DeclaredTest.parse(entry)
                test, path = declared.test, declared.path
                DeclaredPath.parse(path)
            except ValueError as error:
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{field.name}' entry '{entry}' is not 'TEST_ID = PATH' with a relative path: {error}",
                    rejected=(entry,),
                ) from None
            if test not in chosen:
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{field.name}' names '{test}', which is not one of the chosen tests",
                    rejected=(test,),
                )
            if test in seen:
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{field.name}' names '{test}' more than once; each chosen test has one file",
                    rejected=(test,),
                )
            seen.add(test)
            if path not in tracked:
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{field.name}' names '{path}' for '{test}', but that file does not exist at the base commit {self._baseline.sha}",
                    rejected=(path,),
                )
            classname, separator, name = test.partition("::")
            if not separator or not name:
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{field.name}' names '{test}', which is not a JUnit id 'CLASSNAME::NAME'",
                    rejected=(test,),
                )
            if not _names_module(classname, module_of(path)):
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"'{field.name}' names '{path}' for '{test}', but that file's module is '{module_of(path)}', which is not the test's CLASSNAME '{classname}'",
                    rejected=(path,),
                )
            if name not in file_at(self._baseline, path):
                raise Refusal(
                    refusal_id=RefusalId.CHECK_FAILED,
                    what=f"'{field.name}' declares '{path}' for '{test}', but that file at the base commit {self._baseline.sha} does not mention '{name}'",
                    why=f"a test lives in the file that defines it, so a file that does not mention '{name}' cannot be where '{test}' lives",
                    how=f"declare the file that defines '{test}', as '{test} = PATH' with the path of the file that holds '{name}'",
                    field=field.name,
                    rejected=(test,),
                    fault=Fault.VALUE,
                )
            if declared.replacement is not None:
                self._replacement_at_head(field, test, declared.replacement)

    def _replacement_at_head(self, field: Field, test: str, replacement: str) -> None:
        """A named replacement is a test the head holds: one file at the head has its module and mentions its name."""
        classname, separator, name = replacement.partition("::")
        if not separator or not classname.strip() or not name.strip():
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"'{field.name}' names replacement '{replacement}' for '{test}', which is not a JUnit id 'CLASSNAME::NAME'",
                rejected=(replacement,),
            )
        modules = [
            path
            for path in sorted(tracked_paths(self._baseline, REPLACEMENT_REVISION))
            if _names_module(classname, module_of(path))
        ]
        if not modules:
            raise _replacement_refusal(
                field,
                replacement,
                what=f"'{field.name}' names replacement '{replacement}' for '{test}', but no file at the head holds the module '{classname}'",
                why="a replacement is a test the lane holds at its head, so its pass can be observed there, and no file there holds this one",
                how="compose the trunk that adds the replacement into the lane, or name a test that exists at the head, then record equivalence again",
            )
        holders = [
            path
            for path in modules
            if name in file_at(self._baseline, path, REPLACEMENT_REVISION)
        ]
        if not holders:
            raise _replacement_refusal(
                field,
                replacement,
                what=f"'{field.name}' declares replacement '{replacement}' for '{test}', but the file at the head {', '.join(modules)} does not mention '{name}'",
                why=f"a test lives in the file that defines it, so a file that does not mention '{name}' cannot hold the replacement",
                how=f"declare a replacement whose name the file at the head defines, as '{test} = PATH => REPLACEMENT_ID', then record equivalence again",
            )
        if len(holders) > 1:
            raise _replacement_refusal(
                field,
                replacement,
                what=f"'{field.name}' declares replacement '{replacement}' for '{test}', but several files at the head hold it: {', '.join(holders)}",
                why="a replacement has one file at the head, so a name that more than one file mentions does not identify the test",
                how="give the replacement a name that only one file at the head defines, then record equivalence again",
            )

    @staticmethod
    def _declarations(journal: Journal) -> dict[str, DeclaredTest]:
        """Each chosen test the equivalence record declares, with its file and its named replacement, if any."""
        entries = journal.latest_value(EQUIVALENCE, CHOSEN_TEST_FILES) or []
        declared = (DeclaredTest.parse(str(entry)) for entry in entries)
        return {item.test: item for item in declared}

    def _chosen_green(
        self,
        field: Field,
        values: dict[str, Any],
        journal: Journal,
        root: Path,
        argv: list[str] | None,
    ) -> list[str]:
        """The green report holds every chosen test passed, except those the trunk took out of the candidate.

        Only when the lane composed the moved trunk: a chosen test is taken out only when its file changed on the trunk after
        the base and the slice did not touch it (the slice's changes are read from the merge base with the trunk, so the
        trunk's own changes do not count as the slice's); a file both changed keeps the refusal. The surviving chosen tests
        then run once through the same green command on a throwaway export of the trunk tip. A lane that never composed the
        trunk, or has no trunk, behaves as on the base.
        """
        report = values.get(field.name)
        if not report:
            raise field.refuse_missing()
        recorded = journal.latest_value(EQUIVALENCE, "chosen_tests")
        if recorded is None:
            raise field.refuse(
                RefusalId.MISSING_FACT,
                f"'{field.name}' needs the chosen tests of the {EQUIVALENCE} step, which are not recorded",
                fault=Fault.MISSING,
            )
        chosen = [str(name) for name in recorded]
        unpassed = unpassed_chosen_tests(
            chosen, self._report_cases(field, report, root)
        )
        trunk = self._trunk_tip()
        if trunk is None or not self._composed(field, trunk):
            if unpassed:
                self._refuse_unpassed(field, unpassed, "the green run")
            return []
        if argv is None:
            raise field.refuse(
                RefusalId.MISSING_FACT,
                f"'{field.name}' needs the green command given in the same record, so the surviving chosen tests can run on the trunk tip",
                fault=Fault.MISSING,
            )
        declarations = self._declarations(journal)
        declared = {test: item.path for test, item in declarations.items()}
        changes = self._taken_out_by_trunk(field, unpassed, trunk, declared)
        taken = {change.test for change in changes}
        survivors = tuple(test for test in chosen if test not in taken)
        named = tuple(
            (test, item.replacement)
            for test, item in declarations.items()
            if test in taken and item.replacement is not None
        )
        replacements = tuple(replacement for _, replacement in named)
        candidate_missing = set(
            unpassed_chosen_tests(replacements, self._report_cases(field, report, root))
        )
        notice, trunk_missing = self._run_on_trunk_tip(
            field, argv, report, trunk, survivors, replacements
        )
        outcomes = tuple(
            NamedReplacement.judge(
                test,
                replacement,
                missing_on_candidate=replacement in candidate_missing,
                missing_on_trunk_tip=replacement in trunk_missing,
            )
            for test, replacement in named
        )
        cleared = {outcome.test for outcome in outcomes if outcome.cleared}
        values[TRUNK_MOVED] = {
            "trunk": trunk,
            "taken_out": [change.test for change in changes],
            "unverified": [
                change.test for change in changes if change.test not in cleared
            ],
            "survivors": list(survivors),
            "replacements": [outcome.as_value() for outcome in outcomes],
        }
        return [*self._notices(changes, outcomes), notice]

    def _composed(self, field: Field, trunk: str) -> bool:
        """True when the lane composed the moved trunk; a lane that never did behaves as on the base."""
        try:
            return trunk_changes.composed(
                Path(str(self._baseline.top)), str(self._baseline.sha), trunk
            )
        except GitDiffError as error:
            raise field.refuse(
                RefusalId.INPUT_UNREADABLE,
                f"'{field.name}' cannot tell whether the lane composed the trunk from git: {error}",
                fault=Fault.COMMAND,
            ) from None

    def _taken_out_by_trunk(
        self,
        field: Field,
        unpassed: tuple[str, ...],
        trunk: str,
        declared: dict[str, str],
    ) -> list[TrunkChange]:
        """The unpassed tests the trunk took out, each with its trunk commit; every other unpassed test still refuses. A test is taken out only by a change to its declared file, compared exactly, so a record that declares no file takes out nothing."""
        top = Path(str(self._baseline.top))
        base = str(self._baseline.sha)
        try:
            split = split_unpassed(
                unpassed,
                declared,
                trunk_changes.changed_files(top, base, trunk),
                trunk_changes.changed_files(
                    top, trunk_changes.merge_base(top, trunk, "HEAD"), "HEAD"
                ),
            )
            changes = [
                self._trunk_change(top, base, trunk, test_id, declared[test_id])
                for test_id in split.excluded
            ]
        except GitDiffError as error:
            raise field.refuse(
                RefusalId.INPUT_UNREADABLE,
                f"'{field.name}' cannot derive the tests the trunk changed from git: {error}",
                fault=Fault.COMMAND,
            ) from None
        if split.kept:
            undeclared = [test_id for test_id in split.kept if test_id not in declared]
            note = (
                "the trunk moved after the base: a chosen test it removed is taken out only when the equivalence record declares its file in 'chosen_test_files' as 'TEST_ID = PATH'; no file declared for: "
                + ", ".join(undeclared)
                if undeclared
                else ""
            )
            self._refuse_unpassed(
                field,
                split.kept,
                "the green run",
                shared=split.shared_files,
                note=note,
            )
        return changes

    def _run_on_trunk_tip(  # noqa: PLR0913, PLR0917 - the run takes the facts it reads: the field, the green command, the candidate's report, the trunk, and what must hold there
        self,
        field: Field,
        argv: list[str],
        report: list[Any],
        trunk: str,
        survivors: tuple[str, ...],
        replacements: tuple[str, ...],
    ) -> tuple[str, tuple[str, ...]]:
        """Runs the green command once on the trunk tip, exported into the workspace by the pre-feature tree reader and removed
        when the run ends, with its arguments unchanged. The surviving chosen tests must pass there, or the record is refused. A
        path the trunk tip lacks makes the run fail, and the refusal quotes the run's last output, which names that path. The named
        replacements are read there too, and the ones that did not pass are returned, since a replacement that fails keeps its test
        unverified rather than refusing the record. The run is named in the record either way."""
        if not survivors and not replacements:
            return (
                f"trunk-tip run: no surviving chosen test to run on the trunk tip {trunk}",
                (),
            )
        with materialized_tree(
            self._baseline, self._workspace_dir / TRUNK_TIP_FOLDER, trunk
        ) as tree:
            _refuse_report_outside_export(
                field, str(report[0]), ReportFile.leaves_or_links(tree, str(report[0]))
            )
            ReportFile.remove_at(tree, str(report[0]))
            # The candidate root is the repository the pre-feature tree was taken from: the baseline records it as its top.
            candidates = candidate_files_named(
                argv, Path(self._baseline.top or ""), tree
            )
            absent = _absent_green_paths(candidates)
            if absent:
                raise field.refuse(
                    RefusalId.CHECK_FAILED,
                    f"the green command names {', '.join(absent)}, a file of the candidate that the trunk tip {trunk} lacks: the trunk-tip run would run the candidate's copy or fail on it, so the record is refused. WHY: a green-command path under the candidate root that the trunk tip lacks cannot be observed on the trunk tip, whatever kind of file it is (root class decision: any such path is refused; a non-test operand outside the candidate root passes unchanged). HOW: give the file on the trunk tip, or take the path out of the green command, then record craft again",
                    rejected=tuple(absent),
                )
            outcome = self._runner.run(argv, tree)
            if outcome.exit_code != 0 or not ReportFile.written_at(
                tree, str(report[0])
            ):
                # A run that failed or wrote no report of its own proves nothing about the replacements: every one stays unverified.
                missing = tuple(replacements)
                if survivors:
                    raise field.refuse(
                        RefusalId.CHECK_FAILED,
                        f"surviving chosen test(s) did not pass on the trunk tip {trunk}: the green command {outcome.problem or f'exited {outcome.exit_code}'} and wrote no report of its own, so without this slice: {', '.join(survivors)} cannot be observed passing there{_run_output_note(outcome.output, outcome.output_tail, argv)}",
                        rejected=tuple(survivors),
                    )
            else:
                cases = self._report_cases(field, report, tree)
                unpassed = unpassed_chosen_tests(survivors, cases)
                if unpassed:
                    raise field.refuse(
                        RefusalId.CHECK_FAILED,
                        f"surviving chosen test(s) did not pass on the trunk tip {trunk}, without this slice: {', '.join(unpassed)}{_run_output_note(outcome.output, outcome.output_tail, argv)}{_held_note(unpassed, cases)}",
                        rejected=tuple(unpassed),
                    )
                missing = unpassed_chosen_tests(replacements, cases)
        if survivors:
            notice = f"trunk-tip run: passed on the trunk tip {trunk}, without this slice: {', '.join(survivors)}"
        else:
            notice = (
                f"trunk-tip run: ran the named replacement(s) on the trunk tip {trunk}"
            )
        return notice, missing

    @staticmethod
    def _trunk_change(
        top: Path, base: str, trunk: str, test_id: str, path: str
    ) -> TrunkChange:
        commit = trunk_changes.last_change(top, base, trunk, path)
        if commit is None:
            raise GitDiffError(
                f"no commit between {base[:12]} and the trunk changed {path}"
            )
        return TrunkChange(
            test=test_id,
            path=path,
            commit=commit,
            subject=trunk_changes.subject(top, commit),
            replacements=trunk_changes.replacements(top, commit, path),
        )

    @staticmethod
    def _notices(
        changes: list[TrunkChange], outcomes: tuple[NamedReplacement, ...]
    ) -> list[str]:
        if not changes:
            return []
        cleared = {outcome.test: outcome for outcome in outcomes if outcome.cleared}
        lines: list[str] = []
        for change in changes:
            if change.test in cleared:
                lines.append(
                    f"{change.test} is cleared: its named replacement {cleared[change.test].replacement} "
                    "passed on the candidate and on the trunk tip"
                )
            else:
                lines.append(change.describe())
        lines += [
            f"{outcome.test} stays unverified: its named replacement {outcome.replacement} {outcome.reason}"
            for outcome in outcomes
            if not outcome.cleared
        ]
        names = [change.test for change in changes if change.test not in cleared]
        if names:
            noun = "test" if len(names) == 1 else "tests"
            lines.append(
                f"incomplete: {len(names)} chosen {noun} not verified on the candidate: {', '.join(names)}; "
                "the trunk took them out and no replacement has been verified, so the equivalence is not complete"
            )
        return lines

    @staticmethod
    def _trunk_moved_verified(field: Field, journal: Journal) -> None:
        """Handoff refuses while craft's record names a chosen test the trunk took out that is not cleared. A named replacement
        that did not pass is named with the tree it failed on, and the refusal says what, why and how."""
        try:
            state = TrunkMoved.from_record(journal.latest_value("craft", TRUNK_MOVED))
        except MalformedTrunkMoved as error:
            raise Refusal(
                refusal_id=RefusalId.CHECK_FAILED,
                what=f"craft's trunk_moved record is malformed: {error}",
                why="a record that names taken-out tests but no unverified list cannot show which of them are unresolved, so handoff cannot close on it",
                how="record craft again on this candidate, so the record carries the unverified list, then record handoff again",
                field=field.name,
                rejected=(TRUNK_MOVED,),
                fault=Fault.VALUE,
            ) from None
        unverified = list(state.unverified)
        if not unverified:
            return
        if not state.failed:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"incomplete: {len(unverified)} chosen test(s) not verified on the candidate: {', '.join(unverified)}; "
                "the trunk took them out, and no named replacement has passed on the candidate and on the trunk tip",
                rejected=tuple(unverified),
            )
        details = "; ".join(
            f"{item.test} by {item.replacement} {item.reason}" for item in state.failed
        )
        raise Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"incomplete: {len(unverified)} chosen test(s) not verified on the candidate: {', '.join(unverified)}; "
            f"a named replacement did not pass: {details}",
            why="the trunk took each test out, and a test is cleared only when its named replacement passes on the candidate and on the trunk tip",
            how="make each named replacement pass in the candidate's green command and on the trunk tip, then record craft again; or declare another replacement as 'TEST_ID = PATH => REPLACEMENT_ID' in chosen_test_files, then record equivalence and craft again",
            field=field.name,
            rejected=tuple(unverified),
            fault=Fault.VALUE,
        )

    def _trunk_tip(self) -> str | None:
        """The commit at the tip of the configured trunk, or None when the base is unavailable or the trunk is unknown."""
        if not self._baseline.is_available:
            return None
        git = GitRefs(
            str(self._baseline.top),
            str(self._baseline.sha),
            configured=configured_trunk_or_undetermined,
        )
        try:
            return git.trunk_commit(self._home)
        except TrunkUndetermined:
            return None

    @staticmethod
    def _report_cases(field: Field, report: list[Any], root: Path) -> list[Any]:
        return list(
            _reported(
                field, root, str(report[0]), f"the report named by field '{field.name}'"
            ).cases
        )

    @classmethod
    def _every_chosen_passed(
        cls, field: Field, report: list[Any], chosen: list[str], root: Path, where: str
    ) -> None:
        unpassed = unpassed_chosen_tests(chosen, cls._report_cases(field, report, root))
        if unpassed:
            cls._refuse_unpassed(field, unpassed, where)

    @staticmethod
    def _refuse_unpassed(
        field: Field,
        unpassed: tuple[str, ...],
        where: str,
        shared: tuple[str, ...] = (),
        note: str = "",
    ) -> None:
        message = f"chosen test(s) did not pass on {where}, or are absent from its report: {', '.join(unpassed)}"
        if shared:
            message += (
                f"; the slice and the trunk both changed {', '.join(shared)}, "
                "so the deviation table must resolve the tests in those files"
            )
        if note:
            message += f"; {note}"
        raise field.refuse(RefusalId.CHECK_FAILED, message, rejected=tuple(unpassed))

    def _deviation_table(self, field: Field, values: dict[str, Any]) -> None:
        """The items are exactly the statement none, or one or more rows, each naming its migrated tests."""
        if field.name not in values:
            raise field.refuse_missing()
        try:
            DeviationTable.of([str(item) for item in values[field.name]])
        except ValueError as error:
            raise field.refuse(
                RefusalId.PART_INVALID,
                f"field '{field.name}' is neither rows nor the statement none: {error}",
            ) from None

    def _base_tree(self, field: Field, values: dict[str, Any]) -> None:
        """The document is a path the base commit holds, so the arrival is described by what the base already contains."""
        if not values.get(field.name):
            return
        if not self._baseline.is_available:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"the base commit is unavailable, so '{field.name}' cannot be found in it: {self._baseline.reason}",
            )
        document = str(values[field.name][0])
        if document not in tracked_paths(self._baseline):
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"'{document}' is not in the base tree, so it does not describe the arrival already",
                rejected=(document,),
            )

    def _design_without_document(self, field: Field, values: dict[str, Any]) -> None:
        """Without a document the short design is due; with one, no design is due."""
        if values.get("document"):
            return
        if not values.get(field.name):
            raise field.refuse(
                RefusalId.MISSING_FACT,
                f"'{field.name}' is required because no document of the arrival is given",
                fault=Fault.MISSING,
            )

    def _architecture_tests(
        self, field: Field, values: dict[str, Any], root: Path
    ) -> None:
        """Each named architecture test is an existing file, and the green report names it by its module."""
        named = [str(path) for path in values.get(field.name) or []]
        if not named:
            return
        where = {path: ReportFile.locate(root, path) for path in named}
        outside = [path for path in named if where[path] is FileLocation.OUTSIDE]
        if outside:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"architecture test name(s) lead outside the project root, which is not allowed: {', '.join(outside)}",
                rejected=tuple(outside),
            )
        absent = [path for path in named if where[path] is FileLocation.MISSING]
        if absent:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"architecture test file(s) do not exist in the tree: {', '.join(absent)}",
                rejected=tuple(absent),
            )
        report = values.get("results")
        if not report:
            raise field.refuse_missing()
        outcome = _reported(
            field, root, str(report[0]), "the green report named by 'results'"
        )
        classnames = [case.classname for case in outcome.cases]
        unnamed = [
            path
            for path in named
            if not any(_names_module(name, module_of(path)) for name in classnames)
        ]
        if unnamed:
            raise field.refuse(
                RefusalId.CHECK_FAILED,
                f"architecture test file(s) not named by the green report: {', '.join(unnamed)}",
                rejected=tuple(unnamed),
            )

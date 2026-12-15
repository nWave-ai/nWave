"""Role value verbs and immutable draft edits derived from the handoff Spec tree."""

from __future__ import annotations

import json
import posixpath
import shlex
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from enum import Enum
from functools import reduce
from types import MappingProxyType

from nwcore.domain.schema.expand import expanded
from nwcore.domain.schema.id_order import id_order
from nwcore.domain.schema.spec import Spec
from nwcore.domain.schema.spec_builders import array, enum
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.record.declared_paths import declared_paths
from nwcore.record.edit import Add, Remove, Replace, Set
from nwcore.record.empty import EMPTY
from nwcore.record.evidence_dirty import evidence_dirty
from nwcore.record.freeze import freeze
from nwcore.record.record import Record
from nwcore.record.replace_at import replace_at
from nwcore.result.checks import checked, refuse
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.review.answer_commands import answer_command_words, answer_options
from nwcore.review.answer_mechanical import AnswerMechanical
from nwcore.review.answer_stage import AnswerStage
from nwcore.review.answers_of import answers_of
from nwcore.review.check_answer import check_answer
from nwcore.review.danger_floor import DangerFloor
from nwcore.review.derive_verdict import derive_verdict
from nwcore.review.derived_verdict import DerivedIncomplete
from nwcore.review.measured_finding import MeasuredFinding
from nwcore.review.question_answer import QuestionAnswer
from nwcore.review.review_answer import ReviewAnswer
from nwcore.review.review_basis import ReviewBasis
from nwcore.review.review_evidence import ReviewEvidence
from nwcore.review.review_metrics import ReviewMetrics
from nwcore.review.review_rounds import ReviewRounds
from nwdes import handoff as h
from nwdes.requirements_review_scope import RequirementsScope
from nwdes.schema_engine import check, invalid


KINDS = (*h.ROLE_SCHEMAS, "craft", "review")
ROOT_NAMES = ("repo-root", "project-root", "global-config", "feature", "epic", "slice")
BOOL = Spec("boolean")
INTEGER = Spec("integer")


class ReviewSubject(Enum):
    ORACLE = "oracle"
    SLICE = "slice"
    CANDIDATE = "candidate"
    DESIGN = "design"
    REQUIREMENTS = "requirements"


FEATURE_SUBJECTS = (
    ReviewSubject.CANDIDATE,
    ReviewSubject.DESIGN,
    ReviewSubject.REQUIREMENTS,
)
FEATURE_SUBJECT_NAMES = tuple(subject.value for subject in FEATURE_SUBJECTS)

REVIEW_SUBJECT = enum(*(subject.value for subject in ReviewSubject))
CRAFT_FILE = h.record(
    ("path", "change"), path=h.LINE, change=enum("Created", "Modified", "Deleted")
)
CRAFT_COMMAND = h.record(("command", "exit"), command=h.COMMAND, exit=INTEGER)
CRAFT_ACTOR = enum("nw-software-crafter", "nw-functional-software-crafter")
REVIEW_OWNER = enum("oracle", "design", "implementation", "product")
REVIEW_OBSERVATION_REFERENCE = Spec("draft_reference", ("R",))
REVIEW_FINDING = h.record(
    ("what", "why", "how", "locator", "floor", "observation", "owner"),
    what=h.TEXT,
    why=h.TEXT,
    how=h.TEXT,
    locator=h.LINE,
    floor=enum(*(floor.value for floor in DangerFloor)),
    observation=REVIEW_OBSERVATION_REFERENCE,
    owner=REVIEW_OWNER,
)
REVIEW_ANSWER = h.record(
    ("answer",),
    answer=enum(*(answer.value for answer in QuestionAnswer)),
    locator=h.LINE,
    expected=h.TEXT,
    observed=h.TEXT,
    red=h.COMMAND,
    reason=h.TEXT,
    remediation=h.TEXT,
    stage=enum(*(stage.value for stage in AnswerStage)),
    mechanical=enum(*(mechanical.value for mechanical in AnswerMechanical)),
)
REVIEW_OBSERVATION = h.record(("id", "text"), id=h.LINE, text=h.TEXT)
FINDING_ROLES = MappingProxyType(
    {
        "oracle": "nw-acceptance-designer",
        "design": "nw-solution-architect",
        "implementation": MappingProxyType(
            {
                "functional": "nw-functional-software-crafter",
                "object_oriented": "nw-software-crafter",
                "procedural": "nw-software-crafter",
            }
        ),
        "product": "nw-product-owner",
    }
)


def candidate_scope(scope):
    """True for a candidate review, which names the whole feature rather than one slice."""
    return isinstance(scope, _CandidateScope)


def scope_declarations(design, scope):
    """The raw declared paths the review's scope names: one slice's, or every designed slice's
    for a candidate review (or a legacy replay naming no slice). An undeclared slice is refused.
    """
    slices = design.get("slices") if isinstance(design, Mapping) else None
    slices = slices if isinstance(slices, Mapping) else {}
    named = (
        scope.slice if isinstance(scope, (_OracleScope, _SliceScope, Legacy)) else None
    )
    if named is not None and named not in slices:
        return checked(
            (),
            (
                Defect(
                    f"DanglingReference: --slice {named}",
                    f"The design declares no slice {named}, so there is no scope to judge.",
                    "Repeat the review with --slice naming a slice the design declares.",
                ),
            ),
        )
    identities = sorted(slices) if named is None else [named]
    return Built(
        tuple(
            path
            for identity in identities
            for path in declared_paths(slices.get(identity))
        )
    )


UNPROVABLE_FACTS = {
    "directory": "is a directory, so its files are not judged one by one",
    "symlink": "is a symlink, so the judged bytes are those of a file outside the declaration",
    "ignored": "is git-ignored, so git status never reports its changes",
}


def _unprovable(path, reason):
    return Defect(
        f"UnprovableScope: {path}",
        f"The declared path {path} {reason}; the review could not prove its clean state.",
        "Declare a regular, git-visible file path relative to the repository root, POSIX-"
        "spelled, not a directory, symlink, path under a symlinked directory or git-ignored, "
        "in the design, then review again.",
    )


def spelling_problem(path):
    if "\\" in path:
        return "is spelled with a backslash"
    if path.startswith("/") or path[1:2] == ":":
        return "is an absolute path"
    if path.endswith("/"):
        return "ends in a slash, so it names a directory"
    normalised = posixpath.normpath(path)
    if normalised in (".", "..") or normalised.startswith("../"):
        return "leaves the repository or names its root"
    return None


def scope_paths(design, scope, facts=()):
    """The normalised paths a review judges, or its refusal.

    facts holds (declared path, kind) pairs the shell observed on disk and in git; a kind named
    in UNPROVABLE_FACTS makes that declaration unjudgeable. An empty resolved scope is refused:
    it would make every changed path invisible and publish a review that judged nothing.
    """
    declared = scope_declarations(design, scope)
    if isinstance(declared, Refused):
        return declared
    kinds = dict(facts)
    judged = set()
    problems = []
    for raw in declared.value:
        spelling = spelling_problem(raw)
        if spelling is not None:
            problems.append(_unprovable(raw, spelling))
        elif kinds.get(raw) in UNPROVABLE_FACTS:
            problems.append(_unprovable(raw, UNPROVABLE_FACTS[kinds[raw]]))
        else:
            judged.add(posixpath.normpath(raw))
    if not declared.value:
        problems.append(
            Defect(
                "MissingFact: review scope",
                "The reviewed scope declares no oracle, supports or target path, so a "
                "review would judge nothing and publish an accepted record.",
                "Declare the slice's oracle and targets in the design, then review again.",
            )
        )
    return checked(tuple(sorted(judged)), problems)


def review_evidence(  # noqa: PLR0913, PLR0917 - the digest is the composition's injected port (drafts imports no adapter); the six values are the declared review inputs
    commit, status_entries, destinations, scope=(), files=None, digest=None
):
    """Clean-scope evidence: the changed paths the review names, and nothing else.

    A changed path outside the scope is not part of what the review judged, so it never refuses
    the close. An oracle review judges its own files by content instead of by their dirty state.
    """
    owned = frozenset() if files is None else frozenset(path for path, _ in files)
    judged = frozenset(scope)
    return ReviewEvidence(
        commit,
        tuple(
            path
            for code, path in status_entries
            if path in judged
            and path not in owned
            and evidence_dirty(((code, path),), destinations)
        ),
        None if files is None else digest(files),
    )


def oracle_slice(scope):
    """The slice an oracle review approves, or None for any other review scope."""
    return scope.slice if isinstance(scope, _OracleScope) else None


def needs_review_evidence(kind, verb):
    return kind == "review" and verb in ("close", "observation add", "observation set")


def stamp_review(edit, evidence):
    if isinstance(edit, (Add, Replace)) and edit.path == ("observations",):
        return replace(
            edit,
            value=freeze(
                {
                    **edit.value,
                    "commit": evidence.commit,
                    "clean": not evidence.dirty,
                    **_content_field(evidence),
                }
            ),
        )
    return edit


def stamp_waiver(edit, waived_at: str):
    """The date of a waiver is the UTC second nwdes records at the add, passed in by the shell; the owner never types it."""
    if isinstance(edit, Set) and edit.path[:1] == ("waivers",):
        return replace(edit, value=freeze({**edit.value, "waived_at": waived_at}))
    return edit


def _content_field(evidence):
    return {} if evidence.content is None else {"content": evidence.content}


def _approval_field(evidence):
    """The approval fields of an oracle review: the identities its report named with their outcomes,
    and the approved bytes of its declared files. Absent when the slice declares no report."""
    return {} if evidence.approval is None else dict(evidence.approval)


def _stale_why(evidence):
    dirty = (
        "; the reviewed scope has dirty paths " + ", ".join(evidence.dirty)
        if evidence.dirty
        else ""
    )
    return (
        "The observation was not recorded on clean HEAD "
        + evidence.commit
        + " with no dirty path in the reviewed scope and the same oracle content"
        + dirty
        + "."
    )


def _stale_how(evidence, how):
    if not evidence.dirty:
        return how
    return (
        "Commit or revert "
        + ", ".join(evidence.dirty)
        + ", then record the observation again with nwdes review observation add on the clean commit. "
        + how
    )


@dataclass(frozen=True)
class BasisInput:
    """The basis a review close names, and whether the declared review.basis key requires one."""

    text: str | None = None
    required: bool = False
    opt_out: str | None = None


@dataclass(frozen=True)
class ReviewedCommit:
    """A reviewed commit as a stored review record names it: the commit the review judged and the outcome it gave."""

    candidate: str
    outcome: str


NO_BASIS = BasisInput()


def review_record(draft, evidence, outcome, diagnostic, basis=NO_BASIS):
    observations = draft.get("observations", ())
    how = (
        "Record current evidence on clean reviewed HEAD with nwdes review observation add. "
        "To reuse a prior run, record the current comparison establishing unchanged relevant "
        "inputs/runtime and cite the original run commit, argv, exit and output. "
        "Never restamp old output as a new execution; rerun affected checks if equivalence "
        "is unestablished."
    )
    problems = (
        *(
            (
                Defect(
                    "ReviewUnobserved: review",
                    "A review needs evidence recorded by its reviewer.",
                    how,
                ),
            )
            if not observations
            else ()
        ),
        *(
            Defect(
                "StaleObservation: " + row["id"],
                _stale_why(evidence),
                _stale_how(evidence, how),
            )
            for row in observations
            if row.get("commit") != evidence.commit
            or row.get("clean") is not True
            or evidence.dirty
            or row.get("content") != evidence.content
        ),
        *_basis_problems(outcome, basis),
    )
    return checked(
        freeze(
            {
                "answers": draft.get("answers", EMPTY),
                "findings": draft.get("findings", ()),
                "notes": draft.get("notes", ()),
                "observations": observations,
                "commit": evidence.commit,
                "outcome": outcome,
                "diagnostic": diagnostic,
                **_content_field(evidence),
                **_approval_field(evidence),
                **_basis_field(basis),
            }
        ),
        problems,
    )


BASIS_HOW = (
    "Pass --basis with one or more distinct words of "
    f"{ReviewBasis.vocabulary()}, comma separated, and close the review again."
)


def _basis_problems(outcome, basis):
    """What is wrong with the basis of this close: missing while required, given to an accepted review, or outside the closed list."""
    if basis.text is None:
        if outcome == "rejected" and basis.required:
            return (
                Defect(
                    "BasisMissing: review --basis",
                    "A rejected review needs --basis: the reason it blocks, from the closed list.",
                    BASIS_HOW,
                    opt_out=basis.opt_out,
                ),
            )
        return ()
    if outcome != "rejected":
        return (
            Defect(
                "BasisOnAccepted: review --basis",
                "--basis belongs to a rejected review only, and this review is accepted.",
                "Drop --basis, or close the review as rejected with its basis.",
            ),
        )
    return tuple(
        Defect("BasisInvalid: review --basis", problem, BASIS_HOW)
        for problem in ReviewBasis.problems(basis.text)
    )


def _basis_field(basis):
    return {} if basis.text is None else {"basis": ReviewBasis.parse(basis.text).text}


def review_answer_problems(values, rows):
    """Every defect of the answer a verb gives, in one pass, against the rows the prompt printed for its subject and size."""
    answer = ReviewAnswer(
        question=values.get("question"),
        answer=QuestionAnswer(values["answer"]),
        locator=values.get("locator"),
        expected=values.get("expected"),
        observed=values.get("observed"),
        red=values.get("red"),
        reason=values.get("reason"),
        remediation=values.get("remediation"),
        stage=AnswerStage(values["stage"]) if values.get("stage") else None,
        mechanical=AnswerMechanical(values["mechanical"])
        if values.get("mechanical")
        else None,
    )
    return tuple(
        Defect(defect.what, defect.why, defect.how, origin=defect.kind.value)
        for defect in check_answer(answer, {row.id: row for row in rows})
    )


def answer_remedy(identity, subject, slice_id, row):
    """The answer command for one printed row, complete but for its answer word and locator, which the reviewer supplies
    (A4). The words and the options of the row's proof come from nwcore, the one place both tools read them. identity is the
    scope flag and value (--feature f1 or --epic e1, or empty for a project); oracle and slice answers name their slice."""
    words = answer_command_words(row, subject, QuestionAnswer.YES)
    slice_words = (
        ("--slice", str(slice_id))
        if subject in ("oracle", "slice") and slice_id is not None
        else ()
    )
    return shlex.join(
        ["nwdes", *words[:3], *identity.split(), *words[3:5], *slice_words, *words[5:]]
    )


def scope_flags(scope):
    """The scope flag and value a handoff names: --epic for an epic, --feature for a feature, none for a project."""
    if isinstance(scope, h.Epic):
        return f"--epic {scope.id}"
    if isinstance(scope, h.Feature):
        return f"--feature {scope.id}"
    return ""


def answer_instruction(row):
    """What the reviewer replaces in the printed command, and the options a no needs for this row's proof."""
    no_options = ", ".join(
        word for word in answer_options(row, QuestionAnswer.NO) if word.startswith("--")
    )
    return (
        ": replace 'yes' with 'no' or 'not-judged' where it applies and <PATH:LINE> with the path and line the answer rests on, "
        f"such as README.md:1. A 'no' also takes {no_options}; a 'not-judged' takes --reason. "
        "Then close again."
    )


def review_verdict(draft, subject, rows, identity, slice_id):
    """The verdict a review's answers derive, or the refusal that lists what is still open (A4, A27: nothing is chosen)."""
    floors = tuple(
        f"F{number}" for number, _ in enumerate(draft.get("findings", ()), 1)
    )
    observed = {row["id"] for row in draft.get("observations", ())}
    unknown = tuple(
        Defect(
            "UnknownObservation: " + row["observation"],
            "A danger-floor finding cites an observation this review did not record, so the finding has no evidence.",
            "Record the observation with nwdes review observation add, then rerun the finding with --observation R<n> from its reply.",
        )
        for row in draft.get("findings", ())
        if row["observation"] not in observed
    )
    if unknown:
        return checked(None, unknown)
    verdict = derive_verdict(rows, answers_of(draft), floors=floors)
    by_id = {row.id: row for row in rows}
    if isinstance(verdict, DerivedIncomplete):
        return checked(
            None,
            tuple(
                Defect(
                    "MissingAnswer: " + question,
                    "The prompt printed this question and no answer is recorded for it, so the review is still open.",
                    "Answer this question and every other printed question the same way, with "
                    + answer_remedy(identity, subject, slice_id, by_id[question])
                    + answer_instruction(by_id[question]),
                )
                for question in verdict.missing
            ),
        )
    return Built(verdict)


def without_answers(raw):
    """The raw review record with its answers removed and its rejection kept: a working copy that the publish replaces
    still counts as a round, while the answers it carried are the publish's own, never counted twice."""
    parsed = h.parse_json(raw, "review record")
    if isinstance(parsed, Refused) or not isinstance(parsed.value, Mapping):
        return raw
    return record_bytes(
        freeze({**parsed.value, "answers": {}, "findings": [], "notes": []})
    )


def round_entries(records):
    """The reviewed commits the stored review records name, from their raw bytes in the order given.

    A record with no commit field is a legacy record that names no reviewed commit, so it counts as no round. A record
    that cannot be read is refused: a skipped record would move the round count without a trace.
    """
    entries = []
    defects = []
    for raw in records:
        parsed = h.parse_json(raw, "review record")
        if isinstance(parsed, Refused):
            defects.extend(parsed.defects)
            continue
        record = parsed.value
        if not isinstance(record, Mapping):
            continue
        commit = record.get("commit")
        outcome = record.get("outcome")
        if isinstance(commit, str) and isinstance(outcome, str):
            entries.append(ReviewedCommit(commit, outcome))
    return checked(tuple(entries), tuple(defects))


def round_line(records, limit, source):
    """The review round line of raw review records, with the measurement nwexpress prints (ADR-CORE-004 D6)."""
    entries = []
    findings = []
    for raw in records:
        parsed = h.parse_json(raw, "review record")
        if isinstance(parsed, Refused):
            continue
        record = parsed.value
        if not isinstance(record, Mapping):
            continue
        commit = record.get("commit")
        outcome = record.get("outcome")
        if isinstance(commit, str) and isinstance(outcome, str):
            entries.append(ReviewedCommit(commit, outcome))
        findings.extend(
            MeasuredFinding(
                mechanical=row.get("mechanical", ""),
                stage=row.get("stage", ""),
            )
            for row in record.get("findings", ())
            if isinstance(row, Mapping)
        )
        findings.extend(
            MeasuredFinding(
                mechanical=answer.mechanical.value if answer.mechanical else "",
                stage=answer.stage.value if answer.stage else "",
            )
            for answer in answers_of(record).values()
            if answer.answer is QuestionAnswer.NO
        )
    metrics = ReviewMetrics.of(entries, findings)
    return ReviewRounds.of(entries, limit, source).line(metrics)


def owner_lines(findings, paradigm, flags):
    return "\n".join(
        "OWNER "
        + owner
        + " "
        + role
        + " FINDINGS "
        + ",".join(map(str, positions))
        + "\nnwdes review findings "
        + flags
        + " --owner "
        + owner
        for owner, target in FINDING_ROLES.items()
        for positions in (
            tuple(i for i, row in enumerate(findings, 1) if row.owner == owner),
        )
        if positions
        for role in (
            target.get(paradigm, "nw-software-crafter")
            if isinstance(target, Mapping)
            else target,
        )
    )


def owner_findings(findings, owner):
    text = "\n\n".join(
        "\n".join(
            (
                "question: " + row.question,
                "location: " + row.locator,
                "obligation: " + row.obligation,
                "observation: " + row.observation,
                "remediation: " + row.remediation,
            )
        )
        for row in findings
        if row.owner == owner
    )
    return (text or "None.") + "\n"


def review_subject(scope) -> str:
    """The subject name a review scope judges: the list its answers are printed from."""
    if isinstance(scope, _OracleScope):
        return "oracle"
    if isinstance(scope, _SliceScope):
        return "slice"
    if isinstance(scope, _CandidateScope):
        return "candidate"
    if isinstance(scope, _DesignScope):
        return "design"
    if isinstance(scope, RequirementsScope):
        return "requirements"
    return "slice" if scope.slice else "candidate"


@dataclass(frozen=True)
class RoleField:
    name: str
    spec: Spec
    required: bool = False
    repeated: bool = False
    alternative: str | None = None
    role_refused: bool = False

    @property
    def choices(self):
        return self.spec.members if self.spec.kind in ("enum", "adr_status") else None

    @property
    def text(self):
        return self.spec.kind == "text"


@dataclass(frozen=True)
class RoleVerb:
    kind: str
    name: str
    fields: tuple[RoleField, ...]
    exclusive: tuple[tuple[str, ...], ...] = ()

    @property
    def record(self):
        return self.name.rsplit(" ", 1)[0] if " " in self.name else ""

    @property
    def action(self):
        return self.name.rsplit(" ", 1)[-1]


@dataclass(frozen=True)
class _OracleScope:
    slice: str


@dataclass(frozen=True)
class _SliceScope:
    slice: str


@dataclass(frozen=True)
class _CandidateScope:
    pass


@dataclass(frozen=True)
class _DesignScope:
    pass


@dataclass(frozen=True)
class Legacy:
    slice: str | None


ReviewScope = (
    _OracleScope
    | _SliceScope
    | _CandidateScope
    | _DesignScope
    | RequirementsScope
    | Legacy
)


def review_scope(
    subject: str | ReviewSubject | None, slice_id: str | None, *, replay: bool = False
) -> Built[ReviewScope] | Refused:
    if subject is None and replay:
        return Built(Legacy(slice_id))
    parsed_slice = h.parse_slice_id(slice_id)
    try:
        selected = ReviewSubject(subject)
    except (ValueError, TypeError):
        selected = None
    problems = (
        *(parsed_slice.defects if isinstance(parsed_slice, Refused) else ()),
        *(
            (
                Defect(
                    "PartInvalid: --subject",
                    "A live review needs a declared subject; legacy scope is only for replay without a subject.",
                    "Use --subject oracle or slice with --slice S<n>, or --subject candidate without --slice.",
                ),
            )
            if selected is None and not (subject is None and replay)
            else ()
        ),
        *(
            (
                Defect(
                    "PartInvalid: --slice",
                    "An oracle or slice review needs a slice to name its own record.",
                    "Repeat the review verb with --subject "
                    + selected.value
                    + " --slice S<n> naming the reviewed slice.",
                ),
            )
            if selected in (ReviewSubject.ORACLE, ReviewSubject.SLICE)
            and slice_id is None
            else ()
        ),
        *(
            (
                Defect(
                    "PartInvalid: --slice",
                    "A "
                    + selected.value
                    + " review names the complete feature, not an individual slice.",
                    "Repeat the review verb with --subject "
                    + selected.value
                    + " without --slice.",
                ),
            )
            if selected in FEATURE_SUBJECTS and slice_id is not None
            else ()
        ),
    )
    if problems:
        return checked(None, problems)
    match selected:
        case ReviewSubject.ORACLE:
            return Built(_OracleScope(parsed_slice.value))
        case ReviewSubject.SLICE:
            return Built(_SliceScope(parsed_slice.value))
        case ReviewSubject.CANDIDATE:
            return Built(_CandidateScope())
        case ReviewSubject.DESIGN:
            return Built(_DesignScope())
        case ReviewSubject.REQUIREMENTS:
            return Built(RequirementsScope())


@dataclass(frozen=True)
class DraftKey:
    kind: str
    scope: str | ReviewScope | None = None

    def __post_init__(self):
        if (self.kind == "review") != isinstance(self.scope, ReviewScope):
            raise TypeError("Review keys require a scope returned by review_scope.")

    @property
    def filename(self):
        match self.scope:
            case _OracleScope(slice_id):
                suffix = ".oracle." + slice_id
            case _SliceScope(slice_id):
                suffix = ".slice." + slice_id
            case _CandidateScope():
                suffix = ".candidate"
            case _DesignScope():
                suffix = ".design"
            case RequirementsScope():
                suffix = ".requirements"
            case Legacy(slice_id):
                suffix = "." + slice_id if slice_id else ""
            case slice_id:
                suffix = "." + slice_id if slice_id else ""
        return self.kind + suffix + ".json"


@dataclass(frozen=True)
class FieldRequirement:
    name: str
    missing: Callable[[Mapping], tuple[Defect, ...]]


@dataclass(frozen=True)
class Row:
    name: str
    path: tuple[str, ...]
    spec: Spec
    action: str = "add"
    place: str = ""
    scalar: bool = False
    issued_prefix: str = ""
    counter: str = ""
    key: RoleField | None = None
    requirement: FieldRequirement | None = None
    # A keyed row that is only added or removed: no `set` verb is declared for it.
    revisable: bool = True
    # A row whose set verb replaces the retained row for its key declares no remove verb: a second set is the correction.
    removable: bool = True
    # Fields whose text must not be blank.
    filled: tuple[str, ...] = ()

    @property
    def edit_spec(self):
        if not self.issued_prefix:
            return self.spec
        return replace(
            self.spec,
            members=tuple(pair for pair in self.spec.members if pair[0] != "id"),
            required=tuple(name for name in self.spec.required if name != "id"),
        )

    def asked_edit_spec(self, kind, policy):
        """The edit spec with each member the policy asks for required: what the close enforces."""
        return h.asked_schema(kind, self.edit_spec, policy)

    def required_problems(self, values):
        requirement = self.requirement
        return (
            requirement.missing(values)
            if requirement is not None and not values.get(requirement.name)
            else ()
        )

    def blank_problems(self, values):
        return tuple(
            Defect(
                "PartInvalid: --" + name,
                f"The waiver's --{name} is blank; a waiver without it records no decision.",
                f"Pass --{name} with the text of the decider, reason or coverage, then rerun the same nwdes expectations waiver add command.",
            )
            for name in self.filled
            if isinstance(values.get(name), str) and not values[name].strip()
        )

    def role_field(self, group):
        forced = self.requirement is not None and self.requirement.name == group[0].name
        return RoleField(
            group[0].name,
            group[0].spec,
            any(field.required for field in group) or forced,
            group[0].repeated,
            "|".join(dict.fromkeys(field.alternative for field in group))
            if all(field.alternative for field in group)
            else None,
            role_refused=forced,
        )


def _has_identity(spec):
    return bool(spec.identity) or (
        spec.kind == "choice" and any(_has_identity(child) for _, child in spec.members)
    )


def _row_for(kind, verb):
    return next(
        (
            row
            for row in _rows(kind)
            if verb
            in tuple(
                (row.name + " " if row.name else "") + action
                for action in (row.action, "remove", "set")
            )
        ),
        None,
    )


def _scalar(spec):
    return h.record(("text",), text=spec)


def _missing_observation(values):
    if values.get("verdict") == "not_examined":
        return ()
    return (h.uncited_verdict(values.get("expectation")),)


def _missing_floor_observation(values):
    return (
        Defect(
            "MissingFact: --observation",
            "A floor finding names no observation. WHY: the danger floor blocks only on what the examiner observed as a user, so the finding cites that observation.",
            "Record the observation with nwdes examine observation add --text TEXT, then rerun the finding with --observation O<n> from its reply.",
        ),
    )


def _missing_review_floor_observation(values):
    return (
        Defect(
            "MissingFact: --observation",
            "A danger-floor finding names no observation. WHY: the floor blocks only on what the reviewer observed, so the finding cites that observation.",
            "Record the observation with nwdes review observation add --text TEXT, then rerun the finding with --observation R<n> from its reply.",
        ),
    )


def _missing_promise(values):
    return h.slice_promise_problems(EMPTY, (), "product.slice")


def _rows(kind):
    if kind == "product":
        return tuple(
            Row(
                name,
                (key,),
                spec.members[0]
                if spec.members[0].kind in ("record", "choice")
                else _scalar(spec.members[0]),
                scalar=spec.members[0].kind not in ("record", "choice"),
                requirement=(
                    FieldRequirement("promise", _missing_promise)
                    if name == "slice"
                    else None
                ),
            )
            for name, key in (
                ("promise", "promises"),
                ("scope-in", "scope_in"),
                ("scope-out", "scope_out"),
                ("decision", "decisions"),
                ("journey", "journey"),
                ("slice", "slices"),
            )
            for spec in (h.PRODUCT.index[key],)
        )
    if kind == "design":
        names = {
            "decisions": "decision",
            "constraints": "constraint",
            "constructors": "constructor",
            "laws": "law",
            "claims": "claim",
            "states": "state",
            "models": "model",
            "risks": "risk",
            "architectural_tests": "architectural-test",
            "contract_tests": "contract-test",
            "observations": "observation",
        }
        records = tuple(
            Row(
                names.get(key, key.replace("_", "-")),
                ("records", key),
                (
                    h.SHARED_RECORDS.index[key].members[0]
                    if key in ("decisions", "constraints")
                    else spec.members[0]
                )
                if spec.kind == "array"
                else spec,
                "add" if spec.kind == "array" else "set",
                "records",
            )
            for key, spec in h.RECORDS.members
        )
        # Failures and model children have their own authoring verbs.
        records = tuple(
            Row(
                row.name,
                row.path,
                h.record(
                    tuple(k for k in row.spec.required if k != "failures"),
                    **{k: v for k, v in row.spec.members if k != "failures"},
                ),
                row.action,
                row.place,
            )
            if row.name == "boundaries"
            else row
            for row in records
        )
        return (
            Row(
                "paradigm",
                ("paradigm",),
                h.record(("value",), value=h.DESIGN.index["paradigm"]),
                "set",
            ),
            *records,
            Row(
                "failure",
                ("records", "boundaries", "failures"),
                h.FAILURE,
                place="records",
            ),
            *(
                Row(
                    "model-" + name,
                    ("records", "models", "model", key),
                    h.MODEL.index[key].members[0],
                    place="model",
                )
                for name, key in (
                    ("property", "properties"),
                    ("atom", "atoms"),
                    ("mutant", "mutants"),
                )
            ),
            Row(
                "slice",
                (),
                h.record(("oracle",), oracle=h.LINE, supports=array(h.LINE)),
                "set",
                "slice",
            ),
            Row(
                "verification",
                ("verification",),
                h.record(("command",), command=h.COMMAND),
                place="slice",
                scalar=True,
            ),
            Row("target", ("targets",), h.TARGET, place="slice"),
            Row("public-oracle", ("public_oracle",), h.PUBLIC_ORACLE, "set", "slice"),
            Row("prefactoring", ("prefactoring",), h.PREFACTORING, "set", "slice"),
            Row("adr", ("adrs",), h.ADR_ROW),
        )
    if kind == "acceptance":
        return (Row("row", (), h.ACCEPTANCE_ROW),)
    if kind == "expectations":
        return (
            Row("row", ("rows",), h.EXPECTATION_ROW_INPUT),
            Row(
                "waiver",
                ("waivers",),
                h.EXPECTATION_WAIVER_INPUT,
                key=RoleField("row", h.REFERENCE, True),
                revisable=False,
                filled=("by", "reason", "coverage"),
            ),
        )
    if kind == "charter":
        return (
            Row(
                "",
                (),
                h.record(
                    ("intent", "exploration", "negative"),
                    intent=h.TEXT,
                    exploration=h.TEXT,
                    negative=h.TEXT,
                ),
                "set",
            ),
            Row("positive", ("positive",), _scalar(h.TEXT), scalar=True),
        )
    if kind == "examine":
        return (
            Row(
                "observation",
                ("observations",),
                h.EXAMINATION_OBSERVATION,
                issued_prefix="O",
                counter="next_observation",
            ),
            Row(
                "verdict",
                ("verdicts",),
                h.EXAMINATION_VERDICT,
                "set",
                key=RoleField("expectation", h.REFERENCE, True),
                requirement=FieldRequirement("observation", _missing_observation),
            ),
            Row("note", ("notes",), h.EXAMINATION_NOTE, revisable=False),
            Row(
                "finding",
                ("findings",),
                h.EXAMINATION_FINDING,
                requirement=FieldRequirement("observation", _missing_floor_observation),
                revisable=False,
            ),
        )
    if kind == "craft":
        return (
            Row("file", ("files",), CRAFT_FILE),
            Row("command", ("commands",), CRAFT_COMMAND),
        )
    if kind == "review":
        return (
            Row(
                "observation",
                ("observations",),
                REVIEW_OBSERVATION,
                issued_prefix="R",
                counter="next_review_observation",
            ),
            Row(
                "answer",
                ("answers",),
                REVIEW_ANSWER,
                "set",
                key=RoleField("question", h.LINE, True),
                removable=False,
            ),
            Row(
                "note", ("notes",), h.EXAMINATION_NOTE, revisable=False, removable=False
            ),
            Row(
                "finding",
                ("findings",),
                REVIEW_FINDING,
                requirement=FieldRequirement(
                    "observation", _missing_review_floor_observation
                ),
                revisable=False,
                removable=False,
            ),
        )
    return ()


_ALIASES = {
    "promises": "promise",
    "supports": "support",
    "cases": "case",
    "assumptions": "assumption",
    "driven_ports": "driven-port",
    "observations": "observation",
    "obligations": "obligation",
}


def _flag(path):
    return "-".join(_ALIASES.get(part, part.replace("_", "-")) for part in path)


def _fields(spec, path=(), required=True, alternative=None, selected=None):
    if spec.kind == "record":
        present = required or (
            selected is not None
            and any(
                value is not None
                and (name == _flag(path) or name.startswith(_flag(path) + "-"))
                for name, value in selected.items()
            )
        )
        return tuple(
            field
            for name, child in spec.members
            if child.kind != "array"
            or child.members[0].kind not in ("record", "choice")
            for field in _fields(
                child,
                (*path, name),
                present and name in spec.required,
                alternative,
                selected,
            )
        )
    if spec.kind == "choice":
        selector = path or (spec.discriminator,)
        return (
            RoleField(
                _flag(selector), enum(*spec.index), required, alternative=alternative
            ),
            *tuple(
                field
                for tag, child in spec.members
                if selected is None or selected.get(_flag(selector)) == tag
                for field in _fields(
                    child,
                    path if not path else path[:-1],
                    required if selected is not None else False,
                    tag,
                    selected,
                )
            ),
        )
    if spec.kind == "array":
        return (
            RoleField(
                _flag(path),
                spec.members[0],
                required and bool(spec.minimum),
                True,
                alternative,
            ),
        )
    return (RoleField(_flag(path), spec, required, alternative=alternative),)


_VERBS_HELD: dict[tuple[str, int], tuple[object, tuple]] = {}


def role_verbs(kind, policy=None):
    """The verbs of one role kind under one policy, built once per distinct policy.

    The tables are pure over `kind` and `policy`; the cache holds the policy itself
    so a hit means the same object, and its id cannot be reused while held.
    """
    held = _VERBS_HELD.get((kind, id(policy)))
    if held is not None and held[0] is policy:
        return held[1]
    built = _role_verbs(kind, policy)
    _VERBS_HELD[(kind, id(policy))] = (policy, built)
    return built


def _role_verbs(kind, policy=None):
    if kind not in KINDS:
        return ()
    roots = (
        *(
            RoleField(
                name,
                h.IDENTITY if name in ("feature", "epic") else h.LINE,
                name == "slice" and kind in ("acceptance", "craft"),
            )
            for name in ROOT_NAMES
            if name != "slice" or kind not in ("charter", "examine")
        ),
        *((RoleField("subject", REVIEW_SUBJECT, True),) if kind == "review" else ()),
    )
    opening = RoleVerb(
        kind,
        "open",
        (*roots, RoleField("from-current", BOOL, True)),
    )
    outcome = (
        enum("accepted", "rejected")
        if kind in ("craft", "review")
        else enum("accepted", "rejected", "indeterminate")
    )
    closing = RoleVerb(
        kind,
        "close",
        (
            *roots,
            *((RoleField("outcome", outcome, True),) if kind != "review" else ()),
            RoleField("diagnostic", h.TEXT, True),
            *((RoleField("revise", BOOL),) if kind == "expectations" else ()),
            *((RoleField("blocked-by", h.LINE),) if kind == "craft" else ()),
            *((RoleField("basis", h.TEXT),) if kind == "review" else ()),
            *(
                (RoleField("role", CRAFT_ACTOR, role_refused=True),)
                if kind == "craft"
                else ()
            ),
        ),
    )

    def verbs(row):
        selectors = (
            (RoleField("shared", BOOL), RoleField("in", h.REFERENCE))
            if row.place in ("records", "model")
            else (RoleField("in", h.REFERENCE, True),)
            if row.place == "slice"
            else ()
        )
        if row.place == "model":
            selectors = (*selectors, RoleField("model", INTEGER, True))
        if row.key is not None:
            selectors = (*selectors, row.key)
        declared = _fields(row.asked_edit_spec(kind, policy))
        groups = tuple(
            tuple(field for field in declared if field.name == name)
            for name in dict.fromkeys(field.name for field in declared)
        )
        fields = tuple(row.role_field(group) for group in groups)
        exclusive = (("shared", "in"),) if row.place in ("records", "model") else ()
        name = row.name + " " if row.name else ""
        # A retirement of a published promise declares its authority and reason; the write checks the published record.
        remove_fields = (
            ()
            if row.key is not None
            else (RoleField("at", INTEGER), RoleField("id", h.LINE))
        ) + (
            (
                RoleField("amendment-authority", h.TEXT),
                RoleField("amendment-reason", h.TEXT),
            )
            if (kind, row.name) in (("product", "promise"), ("design", "adr"))
            else ()
        )
        return (
            RoleVerb(
                kind,
                name + row.action,
                (*roots, *selectors, *fields),
                (*exclusive, *((row.spec.exclusive,) if row.spec.exclusive else ())),
            ),
            *(
                (
                    RoleVerb(
                        kind,
                        name + "set",
                        (
                            *roots,
                            *selectors,
                            *(
                                (RoleField("id", h.LINE), RoleField("at", INTEGER))
                                if (
                                    row.name in ("decision", "constraint")
                                    and kind == "design"
                                )
                                or bool(row.issued_prefix)
                                else (RoleField("id", h.LINE, True),)
                                if _has_identity(row.spec)
                                else (RoleField("at", INTEGER, True),)
                            ),
                            *fields,
                        ),
                        (
                            *exclusive,
                            *(
                                (("id", "at"),)
                                if (
                                    row.name in ("decision", "constraint")
                                    and kind == "design"
                                )
                                or bool(row.issued_prefix)
                                else ()
                            ),
                            *((row.spec.exclusive,) if row.spec.exclusive else ()),
                        ),
                    ),
                )
                if row.action == "add" and row.revisable
                else ()
            ),
            *(
                (
                    RoleVerb(
                        kind,
                        name + "remove",
                        (*roots, *selectors, *remove_fields),
                        (
                            *exclusive,
                            *((("at", "id"),) if row.key is None else ()),
                        ),
                    ),
                )
                if row.removable
                else ()
            ),
        )

    return (
        opening,
        *tuple(verb for row in _rows(kind) for verb in verbs(row)),
        closing,
        *(
            (
                RoleVerb(
                    kind,
                    "findings",
                    (*roots, RoleField("owner", REVIEW_OWNER, True)),
                ),
            )
            if kind == "review"
            else ()
        ),
        RoleVerb(kind, "abort", roots),
    )


def _value(spec, values, path=()):
    if spec.kind == "record":
        pairs = tuple(
            (name, _value(child, values, (*path, name))) for name, child in spec.members
        )
        if path and not any(value not in (None, (), EMPTY) for _, value in pairs):
            return None
        return Record((name, value) for name, value in pairs if value is not None)
    if spec.kind == "choice":
        selector = values.get(_flag(path or (spec.discriminator,)))
        if selector not in spec.index:
            return None
        body = _value(spec.index[selector], values, path[:-1] if path else ())
        return Record((*body.items(), (spec.discriminator, selector)))
    value = values.get(_flag(path))
    if spec.kind == "array":
        return tuple(value or ())
    return value


def _problems(spec, value, path):
    if spec.kind == "integer":
        return () if type(value) is int else (invalid(path, "Expected an integer."),)
    if spec.kind == "record" and any(
        child.kind == "integer" for _, child in spec.members
    ):
        # Integer leaves belong to command evidence, outside the handoff tree.
        ordinary = h.record(
            tuple(name for name in spec.required if spec.index[name].kind != "integer"),
            **{name: child for name, child in spec.members if child.kind != "integer"},
        )
        return (
            *check(
                ordinary,
                Record((k, v) for k, v in value.items() if k in ordinary.index),
                path,
            ),
            *tuple(
                p
                for k, child in spec.members
                if child.kind == "integer"
                for p in _problems(child, value.get(k), path + "." + k)
            ),
        )
    return check(spec, value, path)


def _kept_adr_members(value):
    """The optional members of an ADR row that a set neither names nor replaces.

    The row type declares them: its selector pair (key or supersedes, exclusive) and
    its prefix. A set that names one selector replaces the other of the pair, so a
    row never holds two; a set that names none keeps the prior selector.
    """
    named = set(value)
    replaced = set(h.ADR_ROW.exclusive) if named & set(h.ADR_ROW.exclusive) else set()
    return tuple(
        name
        for name, _ in h.ADR_ROW.members
        if name not in h.ADR_ROW.required and name not in named | replaced
    )


def prepare_edit(kind, verb, values, previous=None, policy=None):
    row = _row_for(kind, verb)
    if row is None:
        return refuse(
            "PartInvalid: role verb",
            "The record is not declared for this role.",
            "Choose a verb from nwdes " + kind + " --help.",
        )
    path = row.path
    spec = row.asked_edit_spec(kind, policy)
    if row.place in ("records", "model", "slice"):
        selected = values.get("in")
        if row.place == "slice" or selected:
            path = ("slices", selected, *path)
            if row.name in ("decision", "constraint"):
                spec = _scalar(h.TEXT)
        else:
            path = ("shared", *path[1:])
        if row.place in ("records", "model") and bool(values.get("shared")) == bool(
            selected
        ):
            return refuse(
                "PartInvalid: PLACE",
                "Select exactly one of --shared and --in.",
                "Supply the record's owning place.",
            )
        if row.place == "model":
            position = values.get("model")
            if type(position) is not int or position < 1:
                return refuse(
                    "PartInvalid: --model",
                    "Model positions are one-based.",
                    "Select a model previously added in this PLACE.",
                )
            path = tuple(position - 1 if part == "model" else part for part in path)
    if row.key is not None:
        path = (*path, values[row.key.name])
    if verb.endswith("remove"):
        authority, reason = (
            values.get("amendment-authority"),
            values.get("amendment-reason"),
        )
        amendment = (
            Record((("authority", authority), ("reason", reason)))
            if authority is not None and reason is not None
            else None
        )
        return (
            Remove(path, amendment=amendment)
            if row.key is not None
            else Remove(path, values.get("at"), values.get("id"), amendment)
        )
    required = row.required_problems(values)
    if required:
        return checked(None, required)
    blank = row.blank_problems(values)
    if blank:
        return checked(None, blank)
    if kind == "expectations" and row.path == ("rows",):
        sourced = h.source_blind_row_problems(values)
        if sourced:
            return checked(None, sourced)
    value = _value(spec, values)
    if kind == "product" and row.name == "slice":
        defects = h.slice_promise_problems(
            value, value.get("promises", ()), "product.slice"
        )
        if defects:
            return checked(None, defects)
    defects = _problems(spec, value, kind + "." + row.name)
    if defects:
        return checked(None, defects)
    if row.name == "paradigm":
        value = value["value"]
    elif row.scalar or (
        kind == "design" and row.name in ("decision", "constraint") and values.get("in")
    ):
        value = value["command" if row.name == "verification" else "text"]
    if verb.endswith("set") and row.action == "add":
        children = (
            tuple(
                name
                for name, child in spec.members
                if child.kind == "array"
                and child.members[0].kind in ("record", "choice")
            )
            if spec.kind == "record"
            else ()
        ) + (
            _kept_adr_members(value)
            if kind == "design" and row.name == "adr" and isinstance(value, Mapping)
            else ()
        )
        selected_value = (
            Record(
                (name, child) for name, child in value.items() if name not in children
            )
            if isinstance(value, Mapping)
            else value
        )
        return Replace(
            path, selected_value, values.get("at"), values.get("id"), children
        )
    return (
        Add(path, value, row.issued_prefix, row.counter)
        if row.action == "add" and row.key is None
        else Set(path, value, row.name in ("slice", "boundaries") or kind == "charter")
    )


def empty(kind):
    if kind == "craft":
        return Record((("files", ()), ("commands", ())))
    if kind == "review":
        return Record(
            (
                ("answers", EMPTY),
                ("findings", ()),
                ("notes", ()),
                ("observations", ()),
                ("next_review_observation", 1),
            )
        )
    if kind == "examine":
        return Record(
            (("observations", ()), ("verdicts", EMPTY), ("next_observation", 1))
        )
    return () if kind == "acceptance" else EMPTY


_MISSING_MODEL = Defect(
    "DanglingReference: --model",
    "The selected model does not exist in this draft.",
    "Add the model before its children, or select its one-based position.",
)


def _selected_promise(draft, edit):
    """The draft promise row an edit selects: the row of its --id, or the row at its one-based --at position.

    A removal by position retires the row it names, so the guard and the recorder read the row here, never only
    the identity."""
    rows = draft.get("promises", ())
    if edit.identity is not None:
        return next(
            (
                row
                for row in rows
                if isinstance(row, Mapping) and row.get("id") == edit.identity
            ),
            None,
        )
    if type(edit.at) is int and 1 <= edit.at <= len(rows):
        return rows[edit.at - 1]
    return None


def _with_retirement(draft, row, amendment):
    """The draft with the removed published row kept as a retirement, carrying its authority and reason."""
    retired = Record(
        (
            *((name, value) for name, value in row.items() if name != "amendment"),
            ("amendment", amendment),
        )
    )
    return Record(
        (
            *((name, value) for name, value in draft.items() if name != "retired"),
            ("retired", (*tuple(draft.get("retired", ())), retired)),
        )
    )


def _with_adr_release(result, draft, edit, previous):
    """The draft with a removed, published ADR kept as a release carrying its authority and reason.

    A row that is not published (no key, or a key the published design does not declare) is removed
    plainly: there is nothing to release. The key stays in the draft, so the close never issues it again.
    """
    rows = draft.get("adrs", ())
    at = edit.at
    if type(at) is not int or not 1 <= at <= len(rows):
        return result
    key = rows[at - 1].get("key")
    declared = (getattr(previous, "design", None) or {}).get("adrs", ())
    published = next((row for row in declared if row.get("key") == key), None)
    if key is None or published is None:
        return result
    status = published["status"]
    successor = (
        status.removeprefix("Superseded by ")
        if status != status.removeprefix("Superseded by ")
        else None
    )
    released = Record(
        (
            ("key", key),
            ("title", published["title"]),
            ("status", status),
            *((("successor", successor),) if successor else ()),
            ("amendment", edit.amendment),
        )
    )
    return Record(
        (
            *(
                (name, value)
                for name, value in result.items()
                if name != "retired_adrs"
            ),
            ("retired_adrs", (*tuple(result.get("retired_adrs", ())), released)),
        )
    )


def _apply_waiver(draft, edit):
    """A waiver is added to, or removed from, the keyed table of the draft; its row must be in the draft."""
    identity = edit.path[1]
    rows = draft.get("rows", ())
    if not any(isinstance(row, Mapping) and row.get("id") == identity for row in rows):
        return refuse(
            "DanglingReference: waiver " + identity,
            "The draft holds no expectation row with this id, so there is nothing to waive.",
            "Name a row of the fixed set with --row, or open the set with nwdes expectations open --from-current first.",
        )
    waivers = draft.get("waivers", EMPTY)
    if isinstance(edit, Remove):
        if identity not in waivers:
            return refuse(
                "DanglingReference: waiver " + identity,
                "No waiver is recorded for this row in the draft, so there is nothing to remove.",
                "Remove only a waiver that was recorded; nwdes expectations open --from-current shows the fixed rows.",
            )
        kept = Record(
            (name, value) for name, value in waivers.items() if name != identity
        )
        return Record(
            (*((k, v) for k, v in draft.items() if k != "waivers"), ("waivers", kept))
        )
    if identity in waivers:
        return refuse(
            "PartInvalid: waiver " + identity,
            "A waiver is already recorded for this row; one waiver per row keeps the decider record unambiguous.",
            "Remove the recorded waiver with nwdes expectations waiver remove --row "
            + identity
            + " before adding a new one.",
        )
    added = Record((*waivers.items(), (identity, edit.value)))
    return Record(
        (*((k, v) for k, v in draft.items() if k != "waivers"), ("waivers", added))
    )


def apply_edit(draft, edit, previous=None):
    if edit.path[:1] == ("waivers",) and len(edit.path) == 2:
        return _apply_waiver(draft, edit)
    if isinstance(edit, Replace) and edit.path == ("promises",):
        selected = _selected_promise(draft, edit)
        identity = selected.get("id") if selected is not None else None
        defects = h.unauthorised_promise_change(previous, identity, edit.value)
        if defects:
            return checked(None, defects)
    if isinstance(edit, Remove) and edit.path == ("promises",):
        selected = _selected_promise(draft, edit)
        identity = selected.get("id") if selected is not None else None
        defects = h.unauthorised_promise_retirement(previous, identity, edit.amendment)
        if defects:
            return checked(None, defects)
    if isinstance(edit, Add) and edit.issued_prefix:
        number = draft[edit.counter]
        row = Record((("id", edit.issued_prefix + str(number)), *edit.value.items()))
        return Record(
            (
                *draft.items(),
                (edit.counter, number + 1),
                (edit.path[0], (*draft.get(edit.path[0], ()), row)),
            )
        )
    if edit.path == ("slices",) and isinstance(edit, (Add, Replace)):
        if _problems(
            h.PRODUCT.index["promises"], draft.get("promises", ()), "product.promises"
        ):
            return refuse(
                "PartInvalid: product.promises",
                "The draft promises cannot be resolved.",
                "Correct the promises with nwdes product promise add before adding slices.",
            )
        known = h.product_promise_ids(draft, previous)
        if isinstance(known, UnavailableInput):
            return checked(None, (known.defect,))
        defects = h.slice_promise_problems(edit.value, known, "product.slice")
        if defects:
            return checked(None, defects)

    def change(current):
        if isinstance(edit, Add):
            return (*(current if isinstance(current, tuple) else ()), edit.value)
        if isinstance(edit, Set):
            return (
                Record((*current.items(), *edit.value.items()))
                if edit.merge
                and isinstance(current, Mapping)
                and isinstance(edit.value, Mapping)
                else edit.value
            )
        if isinstance(edit, Remove) and edit.at is None and edit.identity is None:
            return None
        if isinstance(edit, Remove) and (
            not isinstance(current, tuple)
            and current not in (EMPTY, None)
            and edit.at == 1
        ):
            return None
        rows = current if isinstance(current, tuple) else ()
        index = (
            edit.at - 1
            if type(edit.at) is int
            else next(
                (
                    i
                    for i, row in enumerate(rows)
                    if isinstance(row, Mapping) and row.get("id") == edit.identity
                ),
                -1,
            )
        )
        if index < 0 or index >= len(rows):
            return refuse(
                "DanglingReference: draft row "
                + str(edit.identity if edit.identity is not None else edit.at),
                "The selected row does not exist in this draft at "
                + ".".join(map(str, edit.path))
                + ".",
                (
                    "Use --id with an id retained by open --from-current."
                    if edit.identity is not None
                    else "Use an existing one-based --at position; "
                    "open --from-current seeds the rows of the published record."
                )
                + (
                    " To create a fresh row, use its add verb instead."
                    if isinstance(edit, Replace)
                    else ""
                ),
            )
        if isinstance(edit, Replace):
            prior = rows[index]
            value = (
                Record(
                    (
                        *(
                            (name, prior[name])
                            for name in edit.children
                            if name in prior
                        ),
                        *edit.value.items(),
                        *((("id", prior["id"]),) if "id" in prior else ()),
                    )
                )
                if isinstance(edit.value, Mapping)
                else edit.value
            )
            return (*rows[:index], value, *rows[index + 1 :])
        return (*rows[:index], *rows[index + 1 :])

    result = replace_at(draft, edit.path, change, _MISSING_MODEL)
    if isinstance(result, Refused):
        return result
    if (
        isinstance(edit, Remove)
        and edit.path == ("promises",)
        and edit.amendment is not None
    ):
        selected = _selected_promise(draft, edit)
        if (
            selected is not None
            and h.published_promise_content(previous, selected.get("id")) is not None
        ):
            return _with_retirement(result, selected, edit.amendment)
    if (
        isinstance(edit, Remove)
        and edit.path == ("adrs",)
        and edit.amendment is not None
    ):
        return _with_adr_release(result, draft, edit, previous)
    return result


def carry_kept(draft, kept, previous):
    """The examination draft with the kept rows' earlier answers written in (A28).

    Each kept row's earlier observations are issued again as draft observations under the draft's own counter
    (next_observation), so no id collides with one the examiner recorded; the counter then moves past them. Shared by
    the live close and the replay of a measured close, so both carry the same answers.
    """
    verdicts = dict(draft.get("verdicts") or {})
    observations = [dict(row) for row in draft.get("observations") or ()]
    number = draft.get("next_observation") or len(observations) + 1
    for identity in kept:
        earlier = previous[identity]
        ids = []
        for text in earlier.get("observations", ()):
            ids.append("O" + str(number))
            observations.append({"id": ids[-1], "text": text})
            number += 1
        verdicts[identity] = {"verdict": earlier["verdict"], "observations": ids}
    return {
        **draft,
        "verdicts": verdicts,
        "observations": observations,
        "next_observation": number,
    }


def seed(previous, kind, slice=None, *, adr_bodies=EMPTY):
    if previous is None:
        return empty(kind)
    if kind in ("craft", "review"):
        if not isinstance(previous, Mapping):
            return refuse(
                "PartInvalid: published " + kind + " run record",
                "Expected an object holding the recorded row collections.",
                "Restore run evidence produced by nwdes "
                + kind
                + " close before retrying open --from-current.",
            )
        # A reopened review keeps no observations and no answers: each is bound to the commit that
        # recorded it, and a new round records its own. Its id counter continues after the published
        # ids, so no new id repeats a published one.
        return freeze(
            {
                name: (
                    max(
                        (
                            id_order(row["id"])[1]
                            for row in previous.get("observations", ())
                        ),
                        default=0,
                    )
                    + 1
                    if kind == "review" and name == "next_review_observation"
                    else ()
                    if kind == "review"
                    and name in ("observations", "notes", "findings")
                    else EMPTY
                    if kind == "review" and name == "answers"
                    else previous.get(name, rows)
                )
                for name, rows in empty(kind).items()
            }
        )
    if kind not in h.ROLE_SCHEMAS:
        return empty(kind)
    if kind == "acceptance":
        value = previous.acceptance.get(slice, ())
    elif kind == "charter":
        value = Record(
            (name, previous.charter[name])
            for name in h.CHARTER.index
            if previous.charter is not None and name in previous.charter
        )
    elif kind == "examine":
        return _seed_examination(previous)
    else:
        value = getattr(previous, kind) or EMPTY
    result = expanded(h.ROLE_SCHEMAS[kind], value, previous.facts)
    if kind == "product" and isinstance(result, Mapping):
        observations = {
            row["id"]: row["observation"] for row in result.get("slices", ())
        }
        result = Record(
            (
                *((k, v) for k, v in result.items() if k != "slices"),
                (
                    "slices",
                    tuple(
                        Record(
                            (
                                *((k, v) for k, v in row.items() if k != "depends_on"),
                                (
                                    "depends_on",
                                    tuple(
                                        observations.get(identity, identity)
                                        for identity in row.get("depends_on", ())
                                    ),
                                ),
                            )
                        )
                        for row in result.get("slices", ())
                    ),
                ),
            )
        )
    if kind == "design" and result.get("adrs"):
        result = Record(
            (
                *((name, value) for name, value in result.items() if name != "adrs"),
                (
                    "adrs",
                    tuple(
                        Record(
                            (
                                *row.items(),
                                *zip(
                                    h.ADR_BODY_FIELDS,
                                    adr_bodies[row["key"]],
                                    strict=True,
                                ),
                            )
                        )
                        if adr_bodies.get(row["key"]) is not None
                        else row
                        for row in result["adrs"]
                    ),
                ),
            )
        )
    return freeze(result)


def _seed_examination(previous):
    verdicts = expanded(
        h.CANONICAL_SCHEMAS["examination"], previous.examination, previous.facts
    )

    def verdict(state, pair):
        observations, recorded = state
        expectation, value = pair
        texts = value.get("observations", ())
        unique = tuple(dict.fromkeys((*observations, *texts)))
        citations = tuple("O" + str(unique.index(text) + 1) for text in texts)
        return unique, (
            *recorded,
            (
                expectation,
                Record(
                    (
                        *(
                            (name, child)
                            for name, child in value.items()
                            if name != "observations"
                        ),
                        ("observations", citations),
                    )
                ),
            ),
        )

    observations, recorded = reduce(
        verdict, sorted(verdicts.items(), key=lambda pair: int(pair[0][1:])), ((), ())
    )
    return Record(
        (
            (
                "observations",
                tuple(
                    Record((("id", "O" + str(index)), ("text", text)))
                    for index, text in enumerate(observations, 1)
                ),
            ),
            ("verdicts", Record(recorded)),
            ("next_observation", len(observations) + 1),
        )
    )


def issued(kind, verb, before, after):
    row = _row_for(kind, verb)
    if row is None or not row.issued_prefix or not verb.endswith("add"):
        return None
    rows = after.get(row.path[0], ())
    return rows[-1]["id"] if len(rows) > len(before.get(row.path[0], ())) else None


def _plain(value, *, keep_null=False):
    if isinstance(value, Mapping):
        return {
            key: _plain(child, keep_null=keep_null)
            for key, child in value.items()
            if keep_null or child is not None
        }
    if isinstance(value, tuple):
        return [_plain(child, keep_null=keep_null) for child in value]
    return value


def envelope_bytes(draft, outcome, diagnostic):
    if isinstance(draft, Mapping) and "next_observation" in draft:
        draft = Record(
            (name, value) for name, value in draft.items() if name != "next_observation"
        )
    return json.dumps(
        {
            "outcome": outcome,
            "diagnostic": diagnostic,
            "payload": _plain(draft) if outcome == "accepted" else None,
        },
        ensure_ascii=False,
    ).encode("utf-8")


def draft_bytes(draft, *, keep_null=False):
    return json.dumps(_plain(draft, keep_null=keep_null), ensure_ascii=False).encode(
        "utf-8"
    )


def record_bytes(record):
    return draft_bytes(record, keep_null=True) + b"\n"


def run(ports, kind, verb, values):
    name = verb.name if isinstance(verb, RoleVerb) else verb
    if name not in tuple(row.name for row in role_verbs(kind)):
        return refuse(
            "PartInvalid: role verb",
            "The requested verb is not declared for this kind.",
            "Use nwdes " + kind + " --help.",
        )
    return ports.run_role(kind, name, values)


def _inline_argument_values(field, value):
    """Leave file-backed text to its reader rather than validating its path as content."""
    if value is None:
        return ()
    if (
        field.text
        and isinstance(value, tuple)
        and len(value) == 2
        and isinstance(value[0], bool)
    ):
        return () if value[0] else (value[1],)
    return (value,)


def argument_problems(kind, name, supplied, previous=None):
    """Compose independent scope and row-argument defects before draft effects."""
    values = {key.replace("_", "-"): value for key, value in supplied.items()}
    scope_problems = ()
    if kind == "review":
        scope = values.get("review-scope")
        if scope is None:
            scope = review_scope(
                values.get("subject"),
                values.get("slice"),
                replay=values.get("review-replay", False),
            )
        scope_problems = scope.defects if isinstance(scope, Refused) else ()
    row = _row_for(kind, name)
    if row is None or name.endswith("remove"):
        return scope_problems
    required = row.required_problems(values)
    if required:
        return (*scope_problems, *required)
    spec = (
        _scalar(h.TEXT)
        if kind == "design"
        and row.name in ("decision", "constraint")
        and values.get("in")
        else row.edit_spec
    )
    active = _fields(spec, selected=values)
    allowed = frozenset(field.name for field in active)
    return (
        *scope_problems,
        *(
            tuple(
                defect
                for field in active
                for value in _inline_argument_values(field, values.get(field.name))
                for defect in _problems(
                    field.spec, value, "review." + row.name + "." + field.name
                )
            )
            if kind == "review"
            else ()
        ),
        *(
            (
                invalid(
                    "--id" if _has_identity(spec) else "--at",
                    "Select the retained row by its identity."
                    if _has_identity(spec)
                    else "This row has no identity; select its one-based position.",
                    True,
                ),
            )
            if name.endswith("set")
            and row.action == "add"
            and values.get("id") is None
            and (
                values.get("at") is None
                or (_has_identity(spec) and not row.issued_prefix)
            )
            else ()
        ),
        *(
            invalid(
                "--" + field.name, "This selected alternative requires its value.", True
            )
            for field in active
            if field.required and values.get(field.name) is None
        ),
        *(
            invalid(
                "--" + field.name,
                "This field does not belong to the selected alternative.",
            )
            for field in _fields(row.edit_spec)
            if field.name not in allowed and values.get(field.name) is not None
        ),
    )

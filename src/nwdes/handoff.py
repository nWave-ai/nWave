"""Canonical handoffs: immutable values, generated schemas and total transitions."""

from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, fields, replace
from functools import cache, cached_property, partial, reduce
from types import MappingProxyType
from typing import TYPE_CHECKING

import nwcore.domain.schema.missing as _missing_owner
import nwcore.domain.schema.paths as _paths_owner
import nwcore.domain.schema.required_error as _required_error_owner
import nwcore.domain.schema.spec as _spec_owner
import nwcore.domain.schema.spec_builders as _spec_builders_owner
import nwcore.examine.examination_outcome as _examination_outcome_owner
import nwcore.examine.source_leaks as _source_leaks_owner
import nwcore.record.canonical_bytes as _canonical_bytes_owner
import nwcore.record.empty as _empty_owner
import nwcore.record.freeze as _freeze_owner
import nwcore.record.layout_text as _layout_text_owner
import nwcore.record.parse_fault as _parse_fault_owner
import nwcore.record.parse_refusal as _parse_refusal_owner
import nwcore.record.record as _record_owner
import nwcore.record.strict_parse as _strict_parse_owner
from nwcore.application.flow.gate import gate
from nwcore.domain.citation.citation import Citation
from nwcore.domain.citation.verdict import CouldNotVerify, Resolved, Unresolved
from nwcore.domain.flow.rule_subject import RuleSubject
from nwcore.domain.paths.locator import split_locator
from nwcore.domain.schema.absent import absent as _absent
from nwcore.domain.schema.content import content_of as _content
from nwcore.domain.schema.expand import expanded
from nwcore.domain.schema.field_units import field_units as _field_units
from nwcore.domain.schema.id_order import id_order
from nwcore.domain.schema.identity_inspection import IdentityInspection
from nwcore.domain.schema.ids import ids as _ids
from nwcore.domain.schema.inspected_fields import InspectedFields
from nwcore.domain.schema.normalize import normalize_input
from nwcore.domain.schema.normalized_input import NormalizedInput
from nwcore.domain.schema.prune import prune
from nwcore.domain.schema.reference_targets import ReferenceTargets as _ReferenceTargets
from nwcore.domain.schema.unavailable import unavailable as _unavailable
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.domain.schema.value_problem import ValueProblem as _ValueProblem
from nwcore.identifier import IDENTIFIER
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.review.examination_metrics import ExaminationMetrics
from nwcore.review.examination_rewalk import ExaminationRewalk
from nwdes import policy as role_policy
from nwdes import prose
from nwdes.schema_engine import FACT_IDENTITY as _FACT_ID
from nwdes.schema_engine import REFERENCE, intern
from nwdes.schema_engine import build as _build
from nwdes.schema_engine import check as _check
from nwdes.schema_engine import id_defects as _id_defects
from nwdes.schema_engine import identity_defects as _identity_defects
from nwdes.schema_engine import invalid as _invalid
from nwdes.schema_engine import mentions_id_kinds as _mentions_id_kinds
from nwdes.schema_engine import ownership_defects as _ownership_defects
from nwdes.schema_engine import prior_row as _prior_row
from nwdes.schema_engine import project_ids as _project_ids
from nwdes.schema_engine import record_locations as _record_locations
from nwdes.schema_engine import reference_available as _reference_available
from nwdes.schema_engine import references as _references
from nwdes.schema_engine import retained_rows as _retained_rows
from nwdes.schema_engine import table_reference_defects as _table_reference_defects


if TYPE_CHECKING:
    from nwcore.domain.schema.table_reference import TableReference


ProgramResolution = Mapping[str, bool]


LINK_KEYS = ("covers", "promises", "depends_on", "slices")


def record(
    required=(),
    identity="",
    *,
    required_error=_required_error_owner.RequiredError.MissingFact,
    **members,
):
    """The vocabulary record: the four link arrays are the references the checker follows."""
    return _spec_builders_owner.record(
        required,
        identity,
        required_error=required_error,
        links=LINK_KEYS,
        **members,
    )


def _document_value(value):
    if isinstance(value, Mapping):
        return value
    if isinstance(value, Handoff):
        return {
            "schema": "nwdes.handoff",
            "version": 4,
            **{
                field.name: getattr(value, field.name)
                for field in fields(value)
                if field.init and field.name != "withdrawals"
            },
        }
    if isinstance(value, (Feature, Epic)):
        return {"kind": value.kind, "id": value.id}
    if isinstance(value, Project):
        return {"kind": "Project"}
    return value


def _present_field(name, child, parent):
    if child not in (None, (), _empty_owner.EMPTY):
        return True
    if name == "rows" and child == ():
        return True
    expectations = parent.get("expectations")
    return (
        name == "examination"
        and isinstance(expectations, Mapping)
        and expectations.get("rows") == ()
    )


def to_data(value):
    if value is None or isinstance(value, (str, int)):
        return value
    value = _document_value(value)
    if isinstance(value, Mapping):
        return {
            name: to_data(child)
            for name, child in value.items()
            if _present_field(name, child, value)
        }
    if isinstance(value, (tuple, list)):
        return [to_data(child) for child in value]
    return value


def _document_tree(value):
    """Plain data for the layout writer: each domain value becomes its document mapping first."""
    if value is None or isinstance(value, (str, int)):
        return value
    if isinstance(value, (tuple, list)):
        return [_document_tree(child) for child in value]
    if not isinstance(value, Mapping):
        converted = _document_value(value)
        if not isinstance(converted, Mapping):
            return converted
        value = converted
    return {name: _document_tree(child) for name, child in value.items()}


def json_text(value):
    """Encode schemas compactly and other JSON in the canonical readable layout."""
    if isinstance(value, Mapping) and "$defs" in value:
        return json.dumps(
            value, ensure_ascii=False, separators=(",", ":"), sort_keys=True
        )
    return _layout_text_owner.layout_text(_document_tree(value))


def serialize(value) -> bytes:
    return _canonical_bytes_owner.canonical_bytes(to_data(value))


@dataclass(frozen=True)
class Project:
    kind: str = "Project"


@dataclass(frozen=True)
class Feature:
    id: str
    kind: str = "Feature"


@dataclass(frozen=True)
class Epic:
    id: str
    kind: str = "Epic"


Scope = Project | Feature | Epic


@dataclass(frozen=True)
class Handoff:
    request: str
    scope: Scope
    work: _record_owner.Record
    counters: _record_owner.Record = _empty_owner.EMPTY
    facts: _record_owner.Record = _empty_owner.EMPTY
    product: _record_owner.Record | None = None
    design: _record_owner.Record | None = None
    acceptance: _record_owner.Record = _empty_owner.EMPTY
    expectations: _record_owner.Record | None = None
    charter: _record_owner.Record | None = None
    examination: _record_owner.Record = _empty_owner.EMPTY
    outside: _record_owner.Record | None = None
    withdrawals: tuple[str, ...] = field(default=(), compare=False, repr=False)

    @cached_property
    def _references(self) -> _ReferenceTargets:
        return _ReferenceTargets(frozenset(_record_ids(self)), slice_ids(self))

    def scoped_records(self, slice=None):
        """Shared records, then the named slice's records or every slice's records."""
        design = self.design or _empty_owner.EMPTY
        slices = design.get("slices") or _empty_owner.EMPTY
        scoped = (
            (slices.get(slice) or _empty_owner.EMPTY,)
            if slice is not None
            else slices.values()
        )
        return tuple(
            part
            for part in (
                design.get("shared"),
                *(own.get("records") for own in scoped),
            )
            if part
        )


@dataclass(frozen=True)
class PreparedHandoff:
    """Defer identity allocation until all independent boundary inspections finish."""

    build: Callable[[], Built[Handoff] | Refused]
    output: RoleInput | None = None


def finish(prepared):
    return prepared if isinstance(prepared, Refused) else prepared.value.build()


TEXT = _spec_owner.Spec("text")
LINE = _spec_owner.Spec("line")
IDENTITY = _spec_owner.Spec("identity")
STRING = _spec_owner.Spec("string")
COMMAND = _spec_owner.Spec("command")
PROMISE_REFERENCE = _spec_owner.Spec("reference", ("P",))
OBLIGATION = _spec_owner.Spec("obligation")
PREFIX = _spec_owner.Spec("prefix")
ADR_STATUS = _spec_owner.Spec("adr_status", ("Proposed", "Accepted"))


REWORK = record(("delta", "reason"), delta=TEXT, reason=TEXT)
WORK = record(
    ("size", "value"),
    size=_spec_builders_owner.enum("S", "M", "L"),
    value=TEXT,
    rework=REWORK,
)
WORK_PATCH = replace(WORK, required=())
# A human-authorised narrowing or change of one promise: who declared it and why. It belongs to the text it was
# recorded with: a promise set that carries no amendment removes it.
AMENDMENT = record(("authority", "reason"), authority=TEXT, reason=TEXT)
PROMISE = _spec_builders_owner.choice(
    Outcome=record(("text",), identity="P", text=TEXT, amendment=AMENDMENT),
    Scenario=record(
        ("title", "given", "when", "then"),
        identity="P",
        title=TEXT,
        given=TEXT,
        when=TEXT,
        then=TEXT,
        amendment=AMENDMENT,
    ),
)
# A published promise retired by its owner: its last text, and the authority and reason that retired it. It carries
# no identity, so a retired id is never a live reference; it is shown to the examiner under the promises.
RETIRED = _spec_builders_owner.choice(
    Outcome=record(
        ("id", "text", "amendment"), id=LINE, text=TEXT, amendment=AMENDMENT
    ),
    Scenario=record(
        ("id", "title", "given", "when", "then", "amendment"),
        id=LINE,
        title=TEXT,
        given=TEXT,
        when=TEXT,
        then=TEXT,
        amendment=AMENDMENT,
    ),
)
SLICE = record(
    ("observation",),
    identity="S",
    observation=TEXT,
    promises=_spec_builders_owner.array(PROMISE_REFERENCE),
    depends_on=_spec_builders_owner.array(STRING),
    work=WORK,
)
PRODUCT = record(
    ("slices",),
    promises=_spec_builders_owner.array(PROMISE),
    retired=_spec_builders_owner.array(RETIRED),
    scope_in=_spec_builders_owner.array(TEXT),
    scope_out=_spec_builders_owner.array(TEXT),
    decisions=_spec_builders_owner.array(
        record(
            ("text", "status"),
            text=TEXT,
            status=_spec_builders_owner.choice(
                Proposed=record(),
                Confirmed=record(),
                Open=record(
                    ("owner",),
                    owner=_spec_builders_owner.enum("Product", "Design", "Acceptance"),
                ),
            ),
        )
    ),
    journey=_spec_builders_owner.array(
        record(("step", "emotion"), step=TEXT, emotion=TEXT)
    ),
    slices=_spec_builders_owner.array(SLICE, 1),
)
TARGET = record(
    ("path", "change"),
    path=LINE,
    change=_spec_builders_owner.enum("Create", "Extend"),
    reason=TEXT,
)
PUBLIC_ORACLE = record(
    ("stimulus", "expected", "falsifier"),
    stimulus=TEXT,
    expected=TEXT,
    falsifier=TEXT,
    promises=_spec_builders_owner.array(PROMISE_REFERENCE),
)
PREFACTORING = record(
    ("move", "preserved", "existing_oracle", "verification"),
    move=TEXT,
    preserved=TEXT,
    existing_oracle=LINE,
    verification=_spec_builders_owner.array(COMMAND, 1),
)
GENERATOR = record(
    ("domain", "size_bound", "seed_policy", "must_include", "shrinking"),
    domain=TEXT,
    size_bound=LINE,
    seed_policy=LINE,
    must_include=_spec_builders_owner.array(TEXT),
    depth_bound=LINE,
    shrinking=TEXT,
)
TREATMENT = _spec_builders_owner.choice(
    Broad=record(
        ("generator", "independent_observation", "falsifier"),
        generator=GENERATOR,
        independent_observation=TEXT,
        falsifier=TEXT,
    ),
    Finite=record(
        ("cases", "reason"), cases=_spec_builders_owner.array(TEXT), reason=TEXT
    ),
    NoTest=record(("reason",), reason=TEXT),
)
FAILURE = record(
    ("condition", "outcome", "observation"),
    identity="B",
    condition=TEXT,
    outcome=_spec_builders_owner.enum("Refusal", "Retry", "Indeterminate"),
    observation=TEXT,
)
BOUNDARIES = record(
    ("driving_port", "dependency_direction"),
    driving_port=TEXT,
    driven_ports=_spec_builders_owner.array(TEXT),
    dependency_direction=TEXT,
    failures=_spec_builders_owner.array(FAILURE),
)
LAW = record(
    ("statement", "kind", "layer", "owner", "treatment"),
    identity="L",
    statement=TEXT,
    kind=_spec_builders_owner.enum(
        "Algebraic", "Invariant", "RoundTrip", "Refinement", "Temporal"
    ),
    layer=_spec_builders_owner.enum(
        "Domain", "Application", "Adapter", "Infrastructure"
    ),
    owner=LINE,
    treatment=TREATMENT,
    evidence=_spec_builders_owner.array(LINE),
)
CLAIM = record(
    (
        "proposition",
        "harm",
        "owner",
        "admitted_input",
        "constructor",
        "consumer",
        "public_observation",
        "bypass",
    ),
    identity="C",
    proposition=TEXT,
    harm=TEXT,
    owner=LINE,
    admitted_input=TEXT,
    constructor=LINE,
    consumer=LINE,
    public_observation=TEXT,
    bypass=TEXT,
)
MODEL = record(
    ("language", "path"),
    language=_spec_builders_owner.enum("Quint", "TlaPlus", "Agda"),
    path=LINE,
    properties=_spec_builders_owner.array(
        record(
            ("name", "kind", "statement", "symbol", "site"),
            name=LINE,
            kind=_spec_builders_owner.enum("Invariant", "Temporal", "Theorem"),
            statement=TEXT,
            symbol=LINE,
            site=LINE,
        )
    ),
    atoms=_spec_builders_owner.array(
        record(
            ("kind", "name", "symbol", "site"),
            kind=_spec_builders_owner.enum("State", "Action", "Constant"),
            name=LINE,
            symbol=LINE,
            site=LINE,
            atomicity=TEXT,
        )
    ),
    assumptions=_spec_builders_owner.array(TEXT),
    mutants=_spec_builders_owner.array(
        record(
            ("description",),
            identity="N",
            description=TEXT,
            kills=_spec_builders_owner.array(LINE),
        )
    ),
)
RECORDS = record(
    decisions=_spec_builders_owner.array(TEXT),
    constraints=_spec_builders_owner.array(TEXT),
    reuse=_spec_builders_owner.array(
        record(
            ("symbol", "locator", "decision", "reason"),
            symbol=LINE,
            locator=LINE,
            decision=_spec_builders_owner.enum(
                "Reuse", "Extend", "Replace", "CreateNew"
            ),
            reason=TEXT,
        )
    ),
    impact=_spec_builders_owner.array(
        record(
            ("kind", "locator", "decision", "reason"),
            kind=LINE,
            locator=LINE,
            decision=_spec_builders_owner.enum(
                "Changed", "Migrated", "UnchangedCompatible"
            ),
            reason=TEXT,
        )
    ),
    agreement=_spec_builders_owner.array(
        record(
            ("contract", "locator", "party", "decision", "reason"),
            contract=LINE,
            locator=LINE,
            party=_spec_builders_owner.enum("Producer", "Consumer"),
            decision=_spec_builders_owner.enum(
                "Migrated", "UnchangedCompatible", "Incompatible"
            ),
            reason=TEXT,
        )
    ),
    not_applicable=_spec_builders_owner.array(
        record(
            ("analysis", "reason"),
            analysis=_spec_builders_owner.enum(
                "reuse",
                "impact",
                "agreement",
                "architectural_tests",
                "contract_tests",
                "prefactoring",
            ),
            reason=TEXT,
        )
    ),
    boundaries=BOUNDARIES,
    observations=_spec_builders_owner.array(
        record(
            ("description", "result_type", "cannot_distinguish"),
            description=TEXT,
            result_type=LINE,
            cannot_distinguish=TEXT,
        )
    ),
    equality=_spec_builders_owner.array(
        record(("under", "definition"), under=LINE, definition=TEXT)
    ),
    constructors=_spec_builders_owner.array(
        record(("name", "signature"), name=LINE, signature=LINE)
    ),
    laws=_spec_builders_owner.array(LAW),
    refuted=_spec_builders_owner.array(
        record(
            ("statement", "cause", "counterexample"),
            statement=TEXT,
            cause=TEXT,
            counterexample=TEXT,
        )
    ),
    claims=_spec_builders_owner.array(CLAIM),
    states=_spec_builders_owner.array(
        record(
            ("kind", "state"),
            kind=_spec_builders_owner.enum("Admitted", "Excluded", "Unknown"),
            state=TEXT,
            owner=LINE,
        )
    ),
    models=_spec_builders_owner.array(MODEL),
    closure=_spec_builders_owner.array(
        record(
            ("subject", "axis", "design", "runtime", "basis"),
            subject=TEXT,
            axis=_spec_builders_owner.enum(
                "Safety", "Inhabitation", "PublicReachability", "Liveness"
            ),
            design=_spec_builders_owner.enum("Pass", "Blocked"),
            runtime=_spec_builders_owner.enum(
                "Observed", "DesignedNotBuilt", "Indeterminate"
            ),
            basis=TEXT,
            evidence=_spec_builders_owner.array(LINE),
        )
    ),
    risks=_spec_builders_owner.array(
        record(
            ("kind", "source", "preserved", "allowed", "forbidden", "residue", "owner"),
            identity="Y",
            kind=_spec_builders_owner.enum(
                "Stressor", "SinglePointOfFailure", "Bypass"
            ),
            source=TEXT,
            preserved=TEXT,
            allowed=TEXT,
            forbidden=TEXT,
            residue=TEXT,
            owner=LINE,
        )
    ),
    architectural_tests=_spec_builders_owner.array(
        record(
            ("obligation", "oracle", "command"),
            identity="T",
            obligation=TEXT,
            oracle=LINE,
            command=COMMAND,
        )
    ),
    contract_tests=_spec_builders_owner.array(
        record(
            (
                "obligation",
                "contract",
                "producer",
                "consumer",
                "observation",
                "oracle",
                "command",
            ),
            identity="T",
            obligation=TEXT,
            contract=LINE,
            producer=LINE,
            consumer=LINE,
            observation=TEXT,
            oracle=LINE,
            command=COMMAND,
        )
    ),
)
SHARED_DECISION = record(
    ("text", "slices"),
    identity="D",
    text=TEXT,
    slices=_spec_builders_owner.array(_spec_owner.Spec("reference", ("S",))),
)
SHARED_CONSTRAINT = replace(SHARED_DECISION, identity="K")
SHARED_RECORDS = replace(
    RECORDS,
    members=tuple(
        (
            name,
            _spec_builders_owner.array(SHARED_DECISION)
            if name == "decisions"
            else _spec_builders_owner.array(SHARED_CONSTRAINT)
            if name == "constraints"
            else spec,
        )
        for name, spec in RECORDS.members
    ),
)

SLICE_DESIGN = record(
    ("oracle", "verification"),
    targets=_spec_builders_owner.array(TARGET),
    oracle=LINE,
    verification=_spec_builders_owner.array(COMMAND, 1),
    supports=_spec_builders_owner.array(LINE),
    report=LINE,
    mutants=LINE,
    public_oracle=PUBLIC_ORACLE,
    prefactoring=PREFACTORING,
    records=RECORDS,
)
SLICE_PATCH = replace(
    SLICE_DESIGN,
    required=(),
    members=tuple(
        (name, replace(spec, required=()) if name == "public_oracle" else spec)
        for name, spec in SLICE_DESIGN.members
    ),
)

# The slice members a policy may ask for by name: each is one record a slice holds once.
SLICE_MEMBERS = MappingProxyType({"prefactoring": PREFACTORING})

ADR_ROW = record(
    ("title", "status", "context", "decision", "alternatives", "consequences"),
    prefix=PREFIX,
    title=LINE,
    status=ADR_STATUS,
    context=TEXT,
    decision=TEXT,
    alternatives=TEXT,
    consequences=TEXT,
    key=LINE,
    supersedes=LINE,
)
ADR_ROW = replace(ADR_ROW, exclusive=("key", "supersedes"))
ADR_BODY_FIELDS = ("title", "context", "decision", "alternatives", "consequences")
ADR_BODY = record(
    ADR_BODY_FIELDS, **{name: ADR_ROW.index[name] for name in ADR_BODY_FIELDS}
)
ADR_SNAPSHOT = record(("key", "title", "status"), key=LINE, title=LINE, status=LINE)
# A published ADR released by its owner before it was built: its key and last title, and the authority and reason.
# The status keeps a supersession chain readable (successor names the ADR it was superseded by, when it was).
# The key stays recorded so it is never issued again and a reopened design does not offer it.
RETIRED_ADR = record(
    ("key", "title", "status", "amendment"),
    key=LINE,
    title=LINE,
    status=LINE,
    successor=LINE,
    amendment=AMENDMENT,
)
DESIGN = record(
    ("paradigm",),
    paradigm=_spec_builders_owner.enum("functional", "object_oriented", "procedural"),
    shared=SHARED_RECORDS,
    slices=_spec_builders_owner.table(SLICE_DESIGN),
    adrs=_spec_builders_owner.array(ADR_ROW),
    retired_adrs=_spec_builders_owner.array(RETIRED_ADR),
)
ACCEPTANCE_ROW = record(
    ("stimulus", "expected", "user_result", "disposition"),
    covers=_spec_builders_owner.array(REFERENCE),
    stimulus=TEXT,
    expected=TEXT,
    user_result=TEXT,
    disposition=_spec_builders_owner.choice(
        Tested=record(
            ("test_path",),
            test_path=LINE,
            test=LINE,
            still_passes_if=TEXT,
            obligations=_spec_builders_owner.array(OBLIGATION),
        ),
        NotTested=record(("reason", "owner"), reason=TEXT, owner=LINE),
    ),
)


def _slices_shape(spec):
    """The same record with each slice checked for shape only; its requirements are checked per slice."""
    return replace(
        spec,
        members=tuple(
            (
                name,
                _spec_builders_owner.table(SLICE_PATCH) if name == "slices" else child,
            )
            for name, child in spec.members
        ),
    )


DESIGN_SHAPE = _slices_shape(DESIGN)
# A stimulus is absent only on the NotTested row of a prose-only slice; the requirement is
# checked where the slice is known (see _acceptance_requirements), never by the shape.
ACCEPTANCE_SHAPE = replace(
    ACCEPTANCE_ROW, required=("expected", "user_result", "disposition")
)

# A typed waiver of a published row: who decided, when nwdes stamped it, why, and where the promise is
# covered instead. The verb takes the first three; nwdes stamps waived_at from the clock at add.
EXPECTATION_WAIVER_INPUT = record(
    ("by", "reason", "coverage"),
    by=TEXT,
    reason=TEXT,
    coverage=TEXT,
)
EXPECTATION_WAIVER = record(
    ("by", "waived_at", "reason", "coverage"),
    by=TEXT,
    waived_at=TEXT,
    reason=TEXT,
    coverage=TEXT,
)
EXPECTATIONS = record(
    rows=_spec_builders_owner.array(
        record(
            ("text",),
            identity="E",
            promises=_spec_builders_owner.array(PROMISE_REFERENCE),
            text=TEXT,
            lacuna=TEXT,
            blocking=_spec_builders_owner.enum("yes", "no"),
            isolated=_spec_builders_owner.enum("yes", "no"),
            needs=TEXT,
        )
    ),
    waivers=_spec_builders_owner.table(EXPECTATION_WAIVER, key="E"),
)

# The row a role records takes every row field but `needs`, whose flag is removed. Stored rows that
# carry `needs` still read: the record shape keeps the member.
EXPECTATION_ROW_INPUT = replace(
    EXPECTATIONS.index["rows"].members[0],
    members=tuple(
        (name, spec)
        for name, spec in EXPECTATIONS.index["rows"].members[0].members
        if name != "needs"
    ),
)

CHARTER = record(
    ("intent", "exploration", "positive", "negative"),
    required_error=_required_error_owner.RequiredError.PartInvalid,
    intent=TEXT,
    exploration=TEXT,
    positive=_spec_builders_owner.array(TEXT, 1),
    negative=TEXT,
)
LEGACY_CHARTERS = _spec_builders_owner.table(CHARTER, key="", key_shape="S")
CHARTER_PART = _spec_builders_owner.choice(
    Feature=CHARTER,
    LegacySlices=record(("slices",), slices=LEGACY_CHARTERS),
)
VERDICT = _spec_builders_owner.choice(
    discriminator="verdict",
    met=record(observations=_spec_builders_owner.array(TEXT)),
    unmet=record(
        ("class",),
        required_error=_required_error_owner.RequiredError.PartInvalid,
        observations=_spec_builders_owner.array(TEXT),
        **{
            "class": _spec_builders_owner.enum(
                "oracle_gap",
                "product_violation",
                "expectation_defect",
                "observation_gap",
            )
        },
    ),
    not_examined=record(
        ("reason",),
        required_error=_required_error_owner.RequiredError.PartInvalid,
        observations=_spec_builders_owner.array(TEXT),
        reason=TEXT,
    ),
)
OBSERVATION_REFERENCE = _spec_owner.Spec("draft_reference", ("O",))
EXAMINATION_OBSERVATION = record(("id", "text"), id=OBSERVATION_REFERENCE, text=TEXT)
EXAMINATION_VERDICT = replace(
    VERDICT,
    members=tuple(
        (
            name,
            replace(
                spec,
                members=tuple(
                    (
                        field,
                        _spec_builders_owner.array(OBSERVATION_REFERENCE)
                        if field == "observations"
                        else child,
                    )
                    for field, child in spec.members
                ),
            ),
        )
        for name, spec in VERDICT.members
    ),
)
# A note (A29): an observation no row names. It never blocks, never reopens the examination and counts no round.
EXAMINATION_NOTE = record(
    ("what", "why", "how", "locator"),
    what=TEXT,
    why=TEXT,
    how=TEXT,
    locator=TEXT,
)
# A floor finding (A29): the examiner, as a user, saw data loss or corruption, a wrong result without a signal, or a
# security defect. It cites the observation it was made from (an O id in the draft) and blocks as an unmet must row.
EXAMINATION_FINDING = record(
    ("what", "why", "how", "locator", "floor"),
    what=TEXT,
    why=TEXT,
    how=TEXT,
    locator=TEXT,
    floor=_spec_builders_owner.enum("loss", "silent-wrong", "security"),
    observation=OBSERVATION_REFERENCE,
)
# The examiner's input has no waiver: only the owner's expectations record one, so an examiner
# cannot set it by its own output.
EXAMINATION_INPUT = record(
    ("observations", "verdicts"),
    observations=_spec_builders_owner.array(EXAMINATION_OBSERVATION),
    verdicts=_spec_builders_owner.table(EXAMINATION_VERDICT, key="E", total=True),
    notes=_spec_builders_owner.array(EXAMINATION_NOTE),
    findings=_spec_builders_owner.array(EXAMINATION_FINDING),
)
# The published examination verdict: the record's text fields plus the copy of the waiver an unmet
# verdict closed with. A copy is taken when the examination closes (see snapshot_waivers).
EXAMINATION_PUBLISHED_VERDICT = replace(
    VERDICT,
    members=tuple(
        (
            name,
            replace(
                spec,
                members=(
                    *spec.members,
                    *(
                        (("waiver", EXPECTATION_WAIVER),)
                        if name in ("unmet", "not_examined")
                        else ()
                    ),
                ),
            ),
        )
        for name, spec in VERDICT.members
    ),
)
# The published outside items of the closed examination (A29). A finding keeps its observation's text, as a verdict does.
# Only the examination that closed holds them: each close publishes the items of its own examination.
EXAMINATION_PUBLISHED_FINDING = replace(
    EXAMINATION_FINDING,
    members=tuple(
        (name, TEXT if name == "observation" else spec)
        for name, spec in EXAMINATION_FINDING.members
    ),
)
EXAMINATION_OUTSIDE = record(
    (),
    notes=_spec_builders_owner.array(EXAMINATION_NOTE),
    findings=_spec_builders_owner.array(EXAMINATION_PUBLISHED_FINDING),
)
ROLE_SCHEMAS = {
    "product": PRODUCT,
    "design": DESIGN,
    "acceptance": _spec_builders_owner.array(ACCEPTANCE_ROW),
    "expectations": EXPECTATIONS,
    "charter": CHARTER,
    "examine": EXAMINATION_INPUT,
}


CANONICAL_PARTS = (
    ("request", TEXT),
    ("work", WORK),
    ("product", PRODUCT),
    (
        "design",
        replace(
            DESIGN,
            members=tuple(
                (
                    name,
                    _spec_builders_owner.array(ADR_SNAPSHOT)
                    if name == "adrs"
                    else spec,
                )
                for name, spec in DESIGN.members
            ),
        ),
    ),
    (
        "acceptance",
        _spec_builders_owner.table(_spec_builders_owner.array(ACCEPTANCE_ROW)),
    ),
    ("expectations", EXPECTATIONS),
    ("charter", CHARTER_PART),
    ("examination", _spec_builders_owner.table(EXAMINATION_PUBLISHED_VERDICT, key="E")),
    ("outside", EXAMINATION_OUTSIDE),
)

# Shape checks of stored and produced parts. They read the same schemas with each slice's
# requirements removed, so printing keeps the declared specs; requirements are checked per slice.
ROLE_CHECKS = MappingProxyType({**ROLE_SCHEMAS, "design": DESIGN_SHAPE})
CHECKED_PARTS = tuple(
    (
        name,
        _slices_shape(spec)
        if name == "design"
        else _spec_builders_owner.table(_spec_builders_owner.array(ACCEPTANCE_SHAPE))
        if name == "acceptance"
        else spec,
    )
    for name, spec in CANONICAL_PARTS
)
CANONICAL_SCHEMAS = MappingProxyType(dict(CANONICAL_PARTS))
_prune = partial(prune, CANONICAL_PARTS)
HANDOFF_INPUT = record(
    schema=STRING,
    version=_spec_owner.Spec("raw"),
    scope=_spec_builders_owner.choice(
        Project=record(),
        Feature=record(("id",), id=LINE),
        Epic=record(("id",), id=LINE),
    ),
    facts=_spec_owner.Spec("raw"),
    counters=_spec_owner.Spec("raw"),
    **dict(CANONICAL_PARTS),
)


SCHEMA_PATHS = tuple(dict.fromkeys(_paths_owner.schema_paths(HANDOFF_INPUT)))

_EMPTY_JSON_ARRAY = re.compile(rb"\[[ \t\r\n]*\]")


def parse_json(data: bytes, path="input", error_kind="PartInvalid"):
    """Decode strict JSON at the nwdes boundary: nwcore parses; nwdes words each refusal."""
    outcome = _strict_parse_owner.strict_parse(data)
    if isinstance(outcome, _parse_refusal_owner.ParseRefusal):
        return checked(None, (_json_defect(outcome, f"{error_kind}: {path}"),))
    return outcome


_JSON_HOW = (
    "Supply only the complete original JSON, allowing JSON whitespace but no status lines, prose or Markdown fences "
    "before or after it. Use strict UTF-8 without a BOM or duplicate keys. Use nwdes role verbs to record role values; "
    "nwdes constructs and serializes their records. Never repair JSON in the host or weaken validation."
)


def _json_defect(refusal, what):
    if refusal.fault is _parse_fault_owner.ParseFault.NESTED_TOO_DEEP:
        return Defect(
            what,
            "The JSON document is nested too deeply to decode into immutable values.",
            "Reduce nested arrays and objects to the structure declared by nwdes schema.",
        )
    if refusal.fault is _parse_fault_owner.ParseFault.DUPLICATE_KEY:
        return Defect(what, "Duplicate JSON key", _JSON_HOW)
    if refusal.fault is _parse_fault_owner.ParseFault.NON_JSON_CONSTANT:
        return Defect(what, "Non-JSON constant " + refusal.detail, _JSON_HOW)
    return Defect(what, refusal.detail, _JSON_HOW)


def missing_flag(name):
    flag = "--" + name.replace("_", "-")
    return Defect(
        "MissingFact: " + flag,
        "Required invocation value is absent.",
        "Supply " + flag + ".",
    )


def _report_defects(verb, flags):
    """A slice that declares --report without --mutants refuses at record time (t-1132): every approved
    identity needs a declared mutant that targets it, and without one the approval refuses each identity."""
    if verb == "slice" and flags.get("report") and not flags.get("mutants"):
        return (
            Defect(
                "MissingFact: --mutants",
                "--report declares an oracle report, but no --mutants does: every approved identity of "
                "the slice needs a declared mutant that targets it, or the approval refuses each identity "
                "with MutantUntargeted.",
                "Declare the mutants with --mutants PATH, a root-relative JSON list of {path, old, new, "
                "targets} objects, or drop --report from the slice set.",
            ),
        )
    return ()


def _missing_work(slice=None):
    path = "product.slices." + slice + ".work" if slice is not None else "work"
    command = (
        "nwdes work set ROOTS SCOPE"
        + (" --slice " + slice if slice is not None else "")
        + " --size S|M|L --value TEXT"
    )
    return _ValueProblem(
        "MissingFact: " + path,
        "The target has no work.",
        "Create the target work with " + command + ".",
        path,
    )


PROSE_REASON = "prose, verified by EXAMINE"
PROSE_OWNER = "EXAMINE"
# Design fields that only an oracle can use: a prose-only slice must not carry them.
_PROSE_FORBIDDEN = (
    "oracle",
    "verification",
    "supports",
    "report",
    "mutants",
    "prefactoring",
)
_PROSE_PUBLIC_FORBIDDEN = ("stimulus", "expected", "falsifier")
# The command-line flag that supplies each forbidden field, where one exists.
_PROSE_FLAGS = MappingProxyType(
    {
        "oracle": "--oracle",
        "verification": "--command",
        "supports": "--support",
        "report": "--report",
        "mutants": "--mutants",
        "public_oracle.stimulus": "--stimulus",
        "public_oracle.expected": "--expected",
        "public_oracle.falsifier": "--falsifier",
    }
)


def is_prose_only(design):
    """Derived, never stored: the slice has targets and every target is a prose asset."""
    rows = design.get("targets") if isinstance(design, Mapping) else None
    return prose.prose_only(
        row.get("path") if isinstance(row, Mapping) else None
        for row in (rows if isinstance(rows, (tuple, list)) else ())
    )


def _supplied_oracle_fields(design):
    """The forbidden fields a design record supplies, in declaration order."""
    fields = design if isinstance(design, Mapping) else _empty_owner.EMPTY
    public = fields.get("public_oracle")
    public = public if isinstance(public, Mapping) else _empty_owner.EMPTY
    return (
        *(name for name in _PROSE_FORBIDDEN if not _absent(fields.get(name))),
        *(
            f"public_oracle.{name}"
            for name in _PROSE_PUBLIC_FORBIDDEN
            if not _absent(public.get(name))
        ),
    )


def _oracle_on_prose(fields, site):
    """One OracleOnProse refusal per supplied field, each with what, why and how."""
    return tuple(
        _ValueProblem(
            f"OracleOnProse: {site(name)}",
            f"{site(name)} supplies an oracle field, but every target of this slice is a "
            "prose asset, and a prose-only slice holds no executable oracle.",
            "Drop the oracle fields from this slice, or name the machine-contract source "
            "file it changes as a target.",
            site(name),
        )
        for name in fields
    )


def _flag_site(slice):
    """Where a forbidden field is named on the command line: its flag, else its design path."""
    return lambda name: _PROSE_FLAGS.get(name, f"design.slices.{slice or 'new'}.{name}")


def _required_defects(spec, path, value):
    """The required fields a record lacks, reported with the kinds its schema gives them."""
    return tuple(
        _invalid(
            f"{path}.{name}",
            "List requires at least one element."
            if spec.index[name].kind == "array"
            else "Required value is missing.",
            _missing_owner.missing_kind(spec, spec.index[name]),
        )
        for name in spec.required_fields
        if name not in value or _absent(value[name])
    )


def _required_slice_defects(path, design):
    """An oracle-bearing slice's required fields, and its public oracle's when it has one."""
    public = design.get("public_oracle")
    return (
        *_required_defects(SLICE_DESIGN, path, design),
        *(
            _required_defects(PUBLIC_ORACLE, f"{path}.public_oracle", public)
            if isinstance(public, Mapping)
            else ()
        ),
    )


def _slice_requirements(identity, design):
    """A prose-only slice forbids oracle fields; any other slice keeps its required fields."""
    path = f"design.slices.{identity}"
    if is_prose_only(design):
        return _oracle_on_prose(
            _supplied_oracle_fields(design), lambda name: f"{path}.{name}"
        )
    return _required_slice_defects(path, design)


def _design_requirements(design):
    """The per-slice rules of a design record; its shape is checked by DESIGN_SHAPE."""
    slices = design.get("slices") if isinstance(design, Mapping) else None
    if not isinstance(slices, Mapping):
        return ()
    return tuple(
        defect
        for identity, own in slices.items()
        if isinstance(own, Mapping)
        for defect in _slice_requirements(identity, own)
    )


# The parts a policy may ask for by dotted path, each with the verb that records the asked item.
# A list is passed through without being named: the rows of acceptance and expectations.
ASKED_VERBS = MappingProxyType(
    {
        "product.scope_out": "product scope-out add",
        "acceptance.covers": "acceptance row add",
        "expectations.rows.promises": "expectations row add",
    }
)
ASKED_PATHS = tuple(ASKED_VERBS)
ASKED_KINDS = tuple(dict.fromkeys(path.split(".")[0] for path in ASKED_PATHS))


def _holds(spec, segments):
    """Whether the record shape holds the member path, lists passed through."""
    if spec.kind == "array":
        return _holds(spec.members[0], segments)
    if not segments:
        return True
    return segments[0] in spec.index and _holds(spec.index[segments[0]], segments[1:])


def _holds_path(path):
    segments = path.split(".")
    root = ROLE_SCHEMAS.get(segments[0])
    return root is not None and _holds(root, segments[1:])


def policy_shape():
    """The members a policy may name: {member: (has a recording verb, is a list of records)}."""
    return {
        **{
            name: (
                spec.kind == "array",
                spec.kind == "array" and spec.members[0].kind == "record",
            )
            for name, spec in RECORDS.members
        },
        **dict.fromkeys(SLICE_MEMBERS, (True, False)),
        **{path: (True, False) for path in ASKED_PATHS if _holds_path(path)},
    }


def recording_verb(member):
    """The verb that records a policy member: its asked path's verb, its slice member's set verb, else its analysis add verb."""
    if member in ASKED_VERBS:
        return ASKED_VERBS[member]
    action = "set" if member in SLICE_MEMBERS else "add"
    return "design " + verb_name(member) + " " + action


def _spec_at(spec, segments):
    """The spec a member path names; a record that does not hold a segment passes it over."""
    if spec.kind == "array":
        return _spec_at(spec.members[0], segments)
    if not segments:
        return spec
    head, rest = segments[0], segments[1:]
    if head in spec.index:
        return _spec_at(spec.index[head], rest)
    return _spec_at(spec, rest)


def member_spec(name):
    """The spec a policy member names: a design analysis in RECORDS, a slice member, or an asked path's part."""
    if name in SLICE_MEMBERS:
        return SLICE_MEMBERS[name]
    segments = name.split(".")
    if len(segments) == 1:
        return _spec_at(RECORDS, segments)
    return _spec_at(ROLE_SCHEMAS[segments[0]], segments[1:])


def asked_spec(spec, segments, minimum):
    """The spec with the member at `segments` required and holding at least `minimum` items.

    A list is passed through without being named, so an acceptance row is reached as
    `covers`. A record that does not hold a segment passes it over, which reaches an
    expectations row through its `rows` list.
    """
    if spec.kind == "array":
        return replace(spec, members=(asked_spec(spec.members[0], segments, minimum),))
    if not segments:
        return spec
    head, rest = segments[0], segments[1:]
    if head not in spec.index:
        return asked_spec(spec, rest, minimum)
    child = spec.index[head]
    if rest:
        updated, required = asked_spec(child, rest, minimum), spec.required
    else:
        updated = (
            replace(
                child,
                minimum=minimum,
                required_error=_required_error_owner.RequiredError.MissingFact,
            )
            if child.kind == "array"
            else child
        )
        required = (
            (*spec.required, head) if head not in spec.required else spec.required
        )
    return replace(
        spec,
        required=required,
        members=tuple(
            (name, updated if name == head else member) for name, member in spec.members
        ),
    )


def asked_schema(kind, spec, policy):
    """The part's spec with every member the policy asks for under `kind` required."""
    if policy is None:
        return spec
    for member in policy.members.values():
        segments = member.name.split(".")
        if member.minimum and segments[0] == kind:
            spec = asked_spec(spec, segments[1:], member.minimum)
    return spec


@cache
def _parsed_policy(text):
    analyses = RECORDS.index["not_applicable"].members[0].index["analysis"].members
    return role_policy.parse(text, policy_shape(), analyses, tuple(SLICE_MEMBERS))


def parse_policy(text):
    """The policy of policy.toml text, parsed once per distinct text."""
    return _parsed_policy(text)


def _rows(records, analysis):
    rows = records.get(analysis) if isinstance(records, Mapping) else None
    return tuple(rows) if isinstance(rows, (tuple, list)) else ()


def _not_applicable(records, analysis):
    return tuple(
        row
        for row in _rows(records, "not_applicable")
        if isinstance(row, Mapping) and row.get("analysis") == analysis
    )


def _code_targets(rows):
    """Normalized paths of the targets a slice owes coverage for: prose targets owe none."""
    return tuple(
        posixpath.normpath(row["path"])
        for row in (rows if isinstance(rows, (tuple, list)) else ())
        if isinstance(row, Mapping)
        and isinstance(row.get("path"), str)
        and not prose.is_prose_path(row["path"])
    )


def _scopes(design):
    """(path, records, slice identity or None for shared, code target paths) per record scope."""
    if not isinstance(design, Mapping):
        return ()
    shared = design.get("shared")
    slices = design.get("slices")
    found = [("design.shared", shared, None, ())] if isinstance(shared, Mapping) else []
    if isinstance(slices, Mapping):
        found.extend(
            (
                f"design.slices.{identity}",
                own.get("records"),
                identity,
                _code_targets(own.get("targets")),
            )
            for identity, own in slices.items()
            if isinstance(own, Mapping)
        )
    return tuple(found)


def _site(row):
    """The (locator, symbol) a row names for the repository to resolve, or None."""
    if not isinstance(row, Mapping) or row.get("decision") == "CreateNew":
        return None
    locator, symbol = row.get("locator"), row.get("symbol")
    return (
        (locator, symbol)
        if isinstance(locator, str) and isinstance(symbol, str)
        else None
    )


ANALYSES = RECORDS.index["not_applicable"].members[0].index["analysis"].members


def reference_sites(data):
    """The (locator, symbol) of every row of an analysis, decoded from design bytes."""
    parsed = parse_json(data, "design")
    if isinstance(parsed, Refused) or not isinstance(parsed.value, Mapping):
        return ()
    payload = parsed.value.get("payload")
    return tuple(
        dict.fromkeys(
            site
            for _, records, _, _ in _scopes(payload)
            for analysis in ANALYSES
            for row in _rows(records, analysis)
            if (site := _site(row)) is not None
        )
    )


def verb_name(analysis):
    """The recording verb's name of an analysis: its record's singular, spelled with hyphens."""
    return analysis.removesuffix("s").replace("_", "-")


def _declares(value):
    return isinstance(value, Mapping) and bool(value)


def _declared_slices(design, analysis):
    """The identities of the slices that hold their own record of a slice member."""
    slices = design.get("slices") if isinstance(design, Mapping) else None
    if not isinstance(slices, Mapping):
        return frozenset()
    return frozenset(
        identity
        for identity, own in slices.items()
        if isinstance(own, Mapping) and _declares(own.get(analysis))
    )


def _shared_records(scopes):
    return next((records for _, records, identity, _ in scopes if identity is None), {})


def _reason_given(row):
    return isinstance(row.get("reason"), str) and bool(row["reason"].strip())


def _matched_target(target, records, shared, analysis):
    return any(
        split_locator(row.get("locator"))[0] == target
        for source in (records, shared)
        for row in _rows(source, analysis)
        if isinstance(row, Mapping) and isinstance(row.get("locator"), str)
    )


def _reason_subjects(scopes):
    return [
        RuleSubject(
            "reason",
            "not-applicable-row",
            {"path": path, "index": index, "reason_given": _reason_given(row)},
        )
        for path, records, _, _ in scopes
        for index, row in enumerate(_rows(records, "not_applicable"), start=1)
        if isinstance(row, Mapping)
    ]


def _exclusivity_subjects(scopes, analysis):
    return [
        RuleSubject(
            "record",
            "analysis",
            {
                "path": path,
                "analysis": analysis,
                "verb": verb_name(analysis),
                "decisions": _rows(records, analysis),
                "reasoned": _not_applicable(records, analysis),
            },
        )
        for path, records, _, _ in scopes
    ]


def _resolution_subjects(scopes, analysis, resolution):
    return [
        RuleSubject(
            "record",
            "site",
            {
                "path": path,
                "analysis": analysis,
                "verb": verb_name(analysis),
                "index": index,
                "locator": site[0],
                "symbol": site[1],
                "resolved": resolution.get(site) is True,
            },
        )
        for path, records, _, _ in scopes
        for index, row in enumerate(_rows(records, analysis), start=1)
        if (site := _site(row)) is not None
    ]


def _record_subjects(scopes, resolution):
    """Per analysis, in the order of ANALYSES: each scope's exclusivity, then each named locator's resolution."""
    return [
        subject
        for analysis in ANALYSES
        for subject in (
            *_exclusivity_subjects(scopes, analysis),
            *_resolution_subjects(scopes, analysis, resolution),
        )
    ]


def _slice_exclusivity_subjects(design, scopes, analysis):
    declared = _declared_slices(design, analysis)
    return [
        RuleSubject(
            "slice",
            "analysis",
            {
                "path": path,
                "analysis": analysis,
                "verb": verb_name(analysis),
                "declared": identity in declared,
                "reasoned": _not_applicable(records, analysis),
            },
        )
        for path, records, identity, _ in scopes
    ]


def _target_subjects(scopes, member):
    analysis = member.name
    shared = _shared_records(scopes)
    return [
        RuleSubject(
            "owed-target",
            "analysis",
            {
                "path": path,
                "analysis": analysis,
                "shape": member.shape,
                "identity": identity,
                "target": target,
                "records_exempt": bool(_not_applicable(records, analysis)),
                "shared_exempt": bool(_not_applicable(shared, analysis)),
                "matched": _matched_target(target, records, shared, analysis),
            },
        )
        for path, records, identity, targets in scopes
        if identity is not None
        for target in targets
    ]


def _design_subjects(scopes, member):
    """A design with code targets owes one record or one reasoned not-applicable of each design-level analysis."""
    analysis = member.name
    if not any(targets for _, _, _, targets in scopes):
        return []
    identity = next(identity for _, _, identity, targets in scopes if targets)
    recorded = any(
        _rows(records, analysis) or _not_applicable(records, analysis)
        for _, records, _, _ in scopes
    )
    return [
        RuleSubject(
            "owed-design",
            "analysis",
            {
                "analysis": analysis,
                "shape": member.shape,
                "identity": identity,
                "recorded": recorded,
            },
        )
    ]


def _slice_subjects(design, scopes, member):
    """A slice with a code target owes one decision of a slice member: its own record or a reasoned not-applicable in the slice or the shared record."""
    analysis = member.name
    declared = _declared_slices(design, analysis)
    shared = _shared_records(scopes)
    return [
        RuleSubject(
            "owed-slice",
            "analysis",
            {
                "path": path,
                "analysis": analysis,
                "shape": member.shape,
                "identity": identity,
                "targets": targets,
                "declared": identity in declared,
                "records_exempt": bool(_not_applicable(records, analysis)),
                "shared_exempt": bool(_not_applicable(shared, analysis)),
            },
        )
        for path, records, identity, targets in scopes
        if identity is not None and targets
    ]


def _owed_subjects(design, scopes, policy):
    """What a size L design owes: a covering decision per code target, a design-level decision, and a slice decision."""
    return [
        *(
            subject
            for member in policy.covering("target")
            for subject in _target_subjects(scopes, member)
        ),
        *(
            subject
            for member in policy.covering("design")
            for subject in _design_subjects(scopes, member)
        ),
        *(
            subject
            for member in policy.covering("slice")
            for subject in _slice_subjects(design, scopes, member)
        ),
    ]


def _design_obligations(design, policy, resolution, size=None, *, rules):
    """Each recorded analysis row resolves, and each scope holds its decisions or one reasoned not-applicable, never both.

    Nothing is owed by a size S or M design: an analysis it does not record is no defect. A size L design
    owes every analysis the policy covers: each code target a row of its target analyses (or a reasoned
    not-applicable), the design a row of each design analysis, and each slice with a code target its
    prefactoring. Each named locator and symbol must resolve (resolution maps the shell's answers), and
    every blank reason is refused. Pure: the coverage rules of the flow pack run over the subjects listed here.
    """
    scopes = _scopes(design)
    subjects = [
        *_reason_subjects(scopes),
        *_record_subjects(scopes, resolution),
        *(
            subject
            for analysis in SLICE_MEMBERS
            for subject in _slice_exclusivity_subjects(design, scopes, analysis)
        ),
    ]
    if size == "L":
        subjects.extend(_owed_subjects(design, scopes, policy))
    return tuple(_word(failure) for failure in gate(rules, subjects))


def _word(failure):
    return _WORDING[failure.rule.refusal](failure.subject.facts)


def _blank_reason_word(facts):
    return Defect(
        f"PartInvalid: {facts['path']}.records.not_applicable[{facts['index']}].reason",
        "A reasoned not-applicable needs a non-empty reason; this one is blank.",
        "Write the reason: nwdes design not-applicable add --in SLICE --analysis ANALYSIS --reason TEXT.",
    )


def _analysis_exclusivity_word(facts):
    analysis = facts["analysis"]
    return Defect(
        f"PartInvalid: {facts['path']}.records.{analysis} holds decisions and a not-applicable",
        "A record scope holds either decisions of an analysis or a reasoned not-applicable of it, never both.",
        f"Remove one of them: nwdes design {facts['verb']} remove --at N, or nwdes design not-applicable remove --at N.",
    )


def _unresolved_site_word(facts):
    locator, symbol, index = facts["locator"], facts["symbol"], facts["index"]
    return Defect(
        f"PartInvalid: {facts['path']}.records.{facts['analysis']}[{index}] names {locator} and {symbol}",
        f"The locator {locator} and symbol {symbol} do not resolve: the file must exist under the repository root, the line must lie within it and the symbol must occur in it.",
        f"Correct the locator or symbol, or remove the row with nwdes design {facts['verb']} remove --at {index}.",
    )


def _slice_exclusivity_word(facts):
    analysis = facts["analysis"]
    return Defect(
        f"PartInvalid: {facts['path']}.{analysis} holds a declaration and a not-applicable",
        f"A slice holds either its {analysis} declaration or a reasoned not-applicable of {analysis}, never both.",
        f"Remove one of them: nwdes design not-applicable remove --at N, or nwdes design {facts['verb']} remove.",
    )


def _target_coverage_word(facts):
    analysis, identity, shape = facts["analysis"], facts["identity"], facts["shape"]
    return Defect(
        f"MissingFact: {facts['path']} target {facts['target']} has no {analysis} decision",
        f"Each code target of a slice needs a record of {analysis} or a reasoned not-applicable before the design closes.",
        f"Record it with nwdes design {verb_name(analysis)} add --in {identity} {shape}, or nwdes design not-applicable add --in {identity} --analysis {analysis} --reason TEXT.",
    )


def _design_coverage_word(facts):
    analysis, identity, shape = facts["analysis"], facts["identity"], facts["shape"]
    return Defect(
        f"MissingFact: design has no {analysis} record",
        f"A design with code targets needs a record of {analysis} or a reasoned not-applicable before the design closes.",
        f"Record it with nwdes design {verb_name(analysis)} add --in {identity} {shape}, or nwdes design not-applicable add --in {identity} --analysis {analysis} --reason TEXT.",
    )


def _slice_coverage_word(facts):
    analysis, identity, shape = facts["analysis"], facts["identity"], facts["shape"]
    targets = ", ".join(facts["targets"])
    return Defect(
        f"MissingFact: {facts['path']} targets {targets} have no {analysis} decision",
        f"Each slice with a code target needs a record of {analysis} or a reasoned not-applicable before the design closes.",
        f"Record it with nwdes {recording_verb(analysis)} --in {identity} {shape}, or nwdes design not-applicable add --in {identity} --analysis {analysis} --reason TEXT.",
    )


def _uncovered_promise_word(facts):
    return Defect(
        "UncoveredPromise: " + facts["id"],
        "No expectation row cites this public promise.",
        "Cover every current public promise in the expectation rows.",
    )


def _missing_expectations_word(facts):
    return Defect(
        "MissingFact: expectations",
        "No expectation set has been fixed.",
        "Fix expectations before applying their verdicts.",
    )


def _expectation_without_verdict_word(facts):
    return _invalid(
        "examine.payload." + facts["id"],
        "The expectation has no supplied verdict.",
        how=EXAMINATION_RECORD_HOW,
    )


def _verdict_without_expectation_word(facts):
    return _invalid(
        "examine.payload." + facts["identity"],
        "The verdict names no current expectation.",
    )


def _uncited_verdict_word(facts):
    return uncited_verdict(facts["identity"])


def _dangling_citation_word(facts):
    return Defect(
        "DanglingReference: examine.payload."
        + facts["identity"]
        + ".observations "
        + facts["citation"],
        "The verdict cites an observation not recorded in this examination draft.",
        EXAMINATION_RECORD_HOW,
    )


_WORDING: Mapping[str, Callable[[Mapping[str, object]], Defect]] = MappingProxyType(
    {
        "blank-reason": _blank_reason_word,
        "analysis-exclusivity": _analysis_exclusivity_word,
        "unresolved-site": _unresolved_site_word,
        "slice-exclusivity": _slice_exclusivity_word,
        "target-coverage": _target_coverage_word,
        "design-coverage": _design_coverage_word,
        "slice-coverage": _slice_coverage_word,
        "uncovered-promise": _uncovered_promise_word,
        "missing-expectations": _missing_expectations_word,
        "expectation-without-verdict": _expectation_without_verdict_word,
        "verdict-without-expectation": _verdict_without_expectation_word,
        "uncited-verdict": _uncited_verdict_word,
        "dangling-citation": _dangling_citation_word,
    }
)


def _is_prose_row(row, facts):
    """A NotTested row whose reason is the prose reason: the one row a prose-only slice holds."""
    disposition = row.get("disposition") if isinstance(row, Mapping) else None
    return (
        isinstance(disposition, Mapping)
        and disposition.get("kind") == "NotTested"
        and facts.get(disposition.get("reason")) == PROSE_REASON
    )


def _acceptance_requirements(acceptance, facts):
    """A row of a slice that is not prose-only keeps its stimulus; a prose row has none."""
    if not isinstance(acceptance, Mapping):
        return ()
    return tuple(
        _invalid(
            f"acceptance.{identity}[{index}].stimulus",
            "Required value is missing.",
            True,
        )
        for identity, rows in acceptance.items()
        if isinstance(rows, (tuple, list))
        for index, row in enumerate(rows)
        if isinstance(row, Mapping)
        and not _is_prose_row(row, facts)
        and _absent(row.get("stimulus"))
    )


def _disposition_requirements(raw, facts):
    """A prose-only slice holds exactly one NotTested row, and it is the prose row.

    Non-prose slices are unconstrained here: an authored acceptance part may hold NotTested
    rows of any reason, owned by the acceptance designer. Mirrors _acceptance_for_design.
    """
    design = raw.get("design")
    acceptance = raw.get("acceptance")
    slices = design.get("slices") if isinstance(design, Mapping) else None
    if not isinstance(slices, Mapping) or not isinstance(acceptance, Mapping):
        return ()
    product = raw.get("product")
    product_ids = (
        {
            row.get("id")
            for row in (product.get("slices") or ())
            if isinstance(row, Mapping)
        }
        if isinstance(product, Mapping)
        else set()
    )
    defects = []
    for identity, own in slices.items():
        if identity not in product_ids or not isinstance(own, Mapping):
            continue
        rows = acceptance.get(identity)
        rows = tuple(rows) if isinstance(rows, (tuple, list)) else ()
        prose_rows = tuple(
            index for index, row in enumerate(rows) if _is_prose_row(row, facts)
        )
        if is_prose_only(own) and (len(rows) != 1 or prose_rows != (0,)):
            defects.append(
                _invalid(
                    f"acceptance.{identity}",
                    "A prose-only slice holds exactly one NotTested row with reason "
                    f"prose, verified by EXAMINE; this slice holds {len(rows)} row(s), "
                    f"of which {len(prose_rows)} is such a row.",
                    True,
                    how="Record the slice again with nwdes slice set so its prose row "
                    "is built, or name the machine-contract source file as a target.",
                )
            )
    return tuple(defects)


def _stored_requirements(raw, facts):
    """Rules a stored handoff meets beyond its shape: per-slice oracle and acceptance rules."""
    return (
        *_design_requirements(raw.get("design")),
        *_acceptance_requirements(raw.get("acceptance"), facts),
        *_disposition_requirements(raw, facts),
    )


def prose_acceptance_row(promises, observation):
    """The one NotTested row of a prose-only slice: EXAMINE verifies the prose it covers."""
    return {
        "covers": tuple(promises),
        "expected": observation,
        "user_result": observation,
        "disposition": {
            "kind": "NotTested",
            "reason": PROSE_REASON,
            "owner": PROSE_OWNER,
        },
    }


def _acceptance_for_design(acceptance, design, product, facts, counters):
    """Each prose-only slice holds exactly one NotTested row; any other slice drops a prose row."""
    rows = dict(acceptance)
    product_rows = {
        row["id"]: row for row in (product or _empty_owner.EMPTY).get("slices", ())
    }
    for identity, own in (
        (design or _empty_owner.EMPTY).get("slices") or _empty_owner.EMPTY
    ).items():
        product_row = product_rows.get(identity)
        if product_row is None:
            continue
        kept = tuple(
            row for row in rows.get(identity, ()) if not _is_prose_row(row, facts)
        )
        if is_prose_only(own):
            built, facts, counters = _build(
                ACCEPTANCE_ROW,
                prose_acceptance_row(
                    product_row.get("promises", ()),
                    facts[product_row["observation"]],
                ),
                None,
                facts,
                counters,
            )
            kept = (built,)
        if kept:
            rows[identity] = kept
        else:
            rows.pop(identity, None)
    return _freeze_owner.freeze(rows), facts, counters


_COVERAGE_TEST_LISTS = ("architectural_tests", "contract_tests")


def _mapping(value):
    return value if isinstance(value, Mapping) else _empty_owner.EMPTY


def _sequence(value):
    return tuple(value) if isinstance(value, (tuple, list)) else ()


def _part_of(previous, name):
    """A stored part of the previous handoff: a Record names it, a Handoff holds it as an attribute."""
    if previous is None:
        return None
    return (
        previous.get(name)
        if isinstance(previous, Mapping)
        else getattr(previous, name, None)
    )


def _binds_obligations(row):
    """Whether a Tested row may bind obligation keys: it names obligation slots, or covers a law or test by its bare id, the legacy binding of a retained row."""
    disposition = _mapping(row.get("disposition"))
    return bool(_sequence(disposition.get("obligations"))) or any(
        isinstance(identity, str) and identity[:1] in ("L", "T")
        for identity in _sequence(row.get("covers"))
    )


def citation_of(row):
    """The citation a Tested row names: its test file and, when given, its test name; None for other rows."""
    disposition = _mapping(row.get("disposition"))
    test_path = disposition.get("test_path")
    if disposition.get("kind") != "Tested" or not isinstance(test_path, str):
        return None
    test = disposition.get("test")
    return Citation(test_path, test if isinstance(test, str) else None)


def coverage_citations(verb, output, previous):
    """The citations the coverage rule reads: those of the Tested rows that bind obligations, stored and newly produced."""
    if verb != "acceptance":
        return ()
    stored = previous.part("acceptance") if isinstance(previous, HandoffInput) else None
    row_sets = (*_mapping(stored).values(), _sequence(getattr(output, "payload", None)))
    citations = (
        citation_of(row)
        for rows in row_sets
        for row in _tested_rows(rows)
        if _binds_obligations(row)
    )
    return tuple(dict.fromkeys(c for c in citations if c is not None))


def _coverage_records(design):
    """Each law and architectural or contract test, with its scope: the slice that records it, or None when shared."""
    scopes = (
        (None, _mapping(_mapping(design).get("shared"))),
        *(
            (identity, _mapping(_mapping(own).get("records")))
            for identity, own in _mapping(_mapping(design).get("slices")).items()
        ),
    )
    return tuple(
        (record, scope)
        for scope, records in scopes
        for name in ("laws", *_COVERAGE_TEST_LISTS)
        for record in _sequence(records.get(name))
        if isinstance(record, Mapping) and isinstance(record.get("id"), str)
    )


def _tested_rows(rows):
    return tuple(
        row
        for row in _sequence(rows)
        if isinstance(row, Mapping)
        and _mapping(row.get("disposition")).get("kind") == "Tested"
    )


def obligation_keys(record):
    """The obligation keys a design record owes, derived from its id and treatment and never stored.

    A finite law owes one key per case, a broad law its generative test and one per must-include
    item, a NoTest law none, and each architectural or contract test its own key. Pure.
    """
    identity = record["id"]
    if identity.startswith("T"):
        return (identity,)
    treatment = _mapping(record.get("treatment"))
    if treatment.get("kind") == "Finite":
        return tuple(
            dict.fromkeys(
                f"{identity}/{case}" for case in _sequence(treatment.get("cases"))
            )
        )
    if treatment.get("kind") == "Broad":
        items = _sequence(_mapping(treatment.get("generator")).get("must_include"))
        return tuple(
            dict.fromkeys((identity, *(f"{identity}/{item}" for item in items)))
        )
    return ()


def owed_obligations(design, slice):
    """Each obligation key the slice owes, with the scope of its record: the slice, or None when shared."""
    return tuple(
        (key, scope)
        for record, scope in _coverage_records(design)
        if scope in (None, slice)
        for key in obligation_keys(record)
    )


def owed_obligation_texts(design, facts, slice):
    """Each item the slice owes, as (line, details), in the order the bundle prints them.

    The line is printed as it is. An own-slice key carries its text on the same line. A shared key is printed
    alone, and its details, one per line, follow it: a shared law or test prints its own text facts under its
    identity (its statement and treatment, or its obligation and observation), and a shared case or must-include
    item prints its fact under its key. A finite law owes cases, not a key, so its identity line carries its
    statement and reason. Every text is a fact the handoff validation already holds, so no item is invented. Pure.
    """
    index = {record["id"]: record for record, _ in _coverage_records(design)}
    entries = []
    headed = set()
    for key, scope in owed_obligations(design, slice):
        if scope is not None:
            entries.append((f"{key} {_obligation_text(index, facts, key)}", ()))
            continue
        identity = key.partition("/")[0]
        if identity not in headed:
            headed.add(identity)
            entries.append((identity, _shared_record_texts(facts, index[identity])))
        if key != identity:
            entries.append((key, (_obligation_text(index, facts, key),)))
    return tuple(entries)


def _shared_record_texts(facts, record):
    """The text facts of one shared record, in print order.

    A test gives its obligation and observation. A broad law gives its statement, then its treatment's domain,
    shrinking, independent observation and falsifier. A finite law gives its statement and its reason.
    """
    texts = _mapping(facts)
    treatment = _mapping(record.get("treatment"))
    generator = _mapping(treatment.get("generator"))
    if record["id"].startswith("T"):
        names = (record.get("obligation"), record.get("observation"))
    elif treatment.get("kind") == "Finite":
        names = (record.get("statement"), treatment.get("reason"))
    elif treatment.get("kind") == "Broad":
        names = (
            record.get("statement"),
            generator.get("domain"),
            generator.get("shrinking"),
            treatment.get("independent_observation"),
            treatment.get("falsifier"),
        )
    else:
        names = ()
    return tuple(texts.get(name, "") for name in names if isinstance(name, str))


def _bound_keys(row, index, retained):
    """The obligation keys one acceptance row binds: its own slots and, for a retained row, every key of each bare id it covers."""
    disposition = _mapping(row.get("disposition"))
    if disposition.get("kind") != "Tested":
        return ()
    legacy = (
        tuple(
            key
            for identity in _sequence(row.get("covers"))
            if isinstance(identity, str) and identity in index
            for key in obligation_keys(index[identity])
        )
        if retained
        else ()
    )
    slots = tuple(
        key for key in _sequence(disposition.get("obligations")) if isinstance(key, str)
    )
    return tuple(dict.fromkeys((*slots, *legacy)))


def _retained_contents(previous, slice):
    """The content of each stored acceptance row of the slice, with its authored text recovered.

    A draft row carries text while a stored row carries fact ids, so a retained row is recognised
    only once both are read as text.
    """
    facts = _part_of(previous, "facts")
    if not isinstance(facts, Mapping):
        return ()
    rows = _sequence(_mapping(_part_of(previous, "acceptance")).get(slice))
    return tuple(_content(expanded(ACCEPTANCE_ROW, row, facts)) for row in rows)


def _binding_rows(design, acceptance, retained, slice):
    """Each acceptance row that binds obligations, as (slice, row, keys).

    A row of the slice being closed is retained when its content equals a stored row of that slice
    (retained holds those contents), and then binds the keys of the bare ids it covers. Rows of
    other slices are stored, so retained.
    """
    index = {record["id"]: record for record, _ in _coverage_records(design)}
    kept = list(retained)
    return tuple(
        (identity, row, keys)
        for identity, rows in acceptance.items()
        for row in _sequence(rows)
        if isinstance(row, Mapping)
        for keys in (
            _bound_keys(row, index, identity != slice or _content(row) in kept),
        )
        if keys
    )


def _obligation_text(index, facts, key):
    """The case text, must-include item, statement or obligation a key names."""
    identity, _, case = key.partition("/")
    texts = _mapping(facts)
    if case:
        return texts.get(case, case)
    record = index.get(identity, _empty_owner.EMPTY)
    field = "obligation" if identity.startswith("T") else "statement"
    return texts.get(record.get(field), "")


def _obligation_defects(design, previous, acceptance, slice, resolution):
    """Every obligation the slice owes is bound by a Tested row.

    A slice-scoped obligation is bound by a row of its own slice; a shared one by a row of any slice,
    checked once every product slice holds acceptance rows. A NoTest law owes no key. Each owed key
    with no binding row is listed (OpenObligation) in one pass. A broad law's generative key must be
    bound by a row whose test resolves (resolution maps each locator to the shell's answer), as the
    old MissingGenerativeTest required. Pure: reads only its parameters and the previous handoff.
    """
    facts = _part_of(previous, "facts")
    retained = _retained_contents(previous, slice)
    index = {record["id"]: record for record, _ in _coverage_records(design)}
    product = _mapping(_mapping(design).get("slices"))
    shared_checked = bool(product) and all(
        _sequence(acceptance.get(identity)) for identity in product
    )
    bindings = _binding_rows(design, acceptance, retained, slice)
    defects = []
    for key, scope in owed_obligations(design, slice):
        if scope is None and not shared_checked:
            continue
        bound = tuple(
            binding
            for binding in bindings
            if key in binding[2] and (scope is None or binding[0] == slice)
        )
        if not bound:
            defects.append(
                Defect(
                    f"OpenObligation: {key} {_obligation_text(index, facts, key)}",
                    f"{key} is an obligation of the design that no Tested row of the acceptance part binds.",
                    f"Record a Tested row of {slice} whose obligations list {key}, with the test that observes it.",
                )
            )
        elif _generative_key(index, key):
            verdicts = tuple(resolution.get(citation_of(row)) for _, row, _ in bound)
            # An unverifiable citation blocks the close whatever the other rows resolve to (DEC2).
            if any(
                isinstance(verdict, CouldNotVerify) for verdict in verdicts
            ) or not any(isinstance(verdict, Resolved) for verdict in verdicts):
                defects.append(_citation_defect(key, verdicts))
    return tuple(defects)


def _citation_defect(key, verdicts):
    """The refusal for a Broad law whose bound citations are not confirmed: could-not-verify when the
    tool cannot read a cited file, otherwise unresolved with the verdict's reason."""
    unverifiable = next((v for v in verdicts if isinstance(v, CouldNotVerify)), None)
    if unverifiable is not None:
        return Defect(
            f"CouldNotVerify: {key} cites {unverifiable.citation.describe()}",
            f"the tool cannot read the cited file as text under the repository root: {unverifiable.reason}. "
            "A citation the tool cannot read is neither a missing test nor a confirmed one, so the close waits for it.",
            f"Cite a test_path that is a UTF-8 text file under the repository root, with its test name as the test field, "
            f"in the Tested row binding {key}.",
        )
    verdict = next((v for v in verdicts if isinstance(v, Unresolved)), None)
    cited = "no cited file" if verdict is None else verdict.citation.describe()
    reason = "no citation of it was checked" if verdict is None else verdict.reason
    return Defect(
        f"UnresolvedTest: {key} cites {cited}",
        f"{key} is a broad law and no test bound to it is confirmed: {reason}.",
        f"Cite the file that declares the generated test as test_path and its name as test, the name "
        f"occurring as a whole word in that file; record both in the Tested row binding {key}.",
    )


def _generative_key(index, key):
    """Whether a key is a broad law's generative-test key: a law id, not a case, of treatment Broad."""
    return (
        "/" not in key
        and _mapping(_mapping(index.get(key)).get("treatment")).get("kind") == "Broad"
    )


def _prose_withdrawals(previous, identity, built):
    """Notices for retained oracle fields that a slice made prose-only no longer carries."""
    retained = (
        (previous.design or _empty_owner.EMPTY).get("slices") or _empty_owner.EMPTY
    ).get(identity) or _empty_owner.EMPTY
    retained_public = retained.get("public_oracle") or _empty_owner.EMPTY
    built_public = built.get("public_oracle") or _empty_owner.EMPTY
    dropped = (
        *(name for name in _PROSE_FORBIDDEN if name in retained and name not in built),
        *(
            f"public_oracle.{name}"
            for name in _PROSE_PUBLIC_FORBIDDEN
            if name in retained_public and name not in built_public
        ),
    )
    return tuple(
        f"WITHDRAWN WHAT: design.slices.{identity}.{name} | WHY: slice set made "
        f"{identity} prose-only, so its retained {name} is no longer carried. | "
        "HOW: a prose-only slice holds no oracle fields; name a machine-contract source "
        "file as a target to keep an oracle."
        for name in dropped
    )


def check_adr_row(row, path):
    return _check(ADR_ROW, row, path)


def check_adr_selector(value, path):
    return _check(LINE, value, path)


def adr_body_units(row, path):
    def unit(name):
        value = row.get(name)
        problems = (
            (_invalid(path + "." + name, "Required value is missing.", True),)
            if _absent(value)
            else _check(ADR_BODY.index[name], value, path + "." + name)
        )
        return UnavailableInput(problems[0]) if problems else value

    return _record_owner.Record((name, unit(name)) for name in ADR_BODY_FIELDS)


def adr_prefix_input(row):
    prefix = row.get("prefix", "")
    return checked(prefix, _check(PREFIX, prefix, "design.adrs.prefix"))


def adr_status_input(row):
    status = row.get("status")
    return checked(
        status, _check(ADR_ROW.index["status"], status, "design.adrs.status")
    )


FLAG_SPECS = (
    ("request", TEXT, "--request"),
    ("size", WORK.index["size"], "work.size"),
    ("value", TEXT, "work.value"),
    ("paradigm", DESIGN.index["paradigm"], "--paradigm"),
    ("observation", TEXT, "--observation"),
    ("oracle", LINE, "oracle"),
    ("command", _spec_builders_owner.array(COMMAND), "verification"),
    ("report", LINE, "report"),
    ("mutants", LINE, "mutants"),
    ("stimulus", TEXT, "stimulus"),
    ("expected", TEXT, "expected"),
    ("falsifier", TEXT, "falsifier"),
    ("delta", TEXT, "work.rework.delta"),
    ("reason", TEXT, "work.rework.reason"),
)


def _flag_unit(spec, value, path):
    if isinstance(value, UnavailableInput):
        return value
    if spec.kind == "array" and isinstance(value, (tuple, list)):
        return tuple(
            _flag_unit(spec.members[0], child, f"{path}[{index}]")
            for index, child in enumerate(value)
        )
    problems = _check(spec, value, path)
    return UnavailableInput(problems[0]) if problems else _freeze_owner.freeze(value)


def _future_reference_checks(previous, kind, decoded):
    if kind not in ("product", "design", "expectations"):
        return ()
    if isinstance(getattr(previous, kind), UnavailableInput):
        return ()
    kinds = ROLE_SCHEMAS[kind].id_kinds
    payload = decoded.payload
    current_uses = kind != "product" and _mentions_id_kinds(
        ROLE_SCHEMAS[kind], payload, kinds
    )
    if not current_uses and not any(
        _mentions_id_kinds(spec, getattr(previous, name), kinds)
        for name, spec in CANONICAL_PARTS
        if name != kind and spec.has_references
    ):
        return ()
    inspection = IdentityInspection(
        kind,
        tuple(
            problem.path
            for problem in decoded.shape_errors
            if isinstance(problem, _ValueProblem)
        ),
    )
    projected = _project_ids(
        ROLE_SCHEMAS[kind], payload, getattr(previous, kind), previous.facts, inspection
    )
    slices = (
        tuple(identity for identity in projected if identity.startswith("S"))
        if kind == "product"
        else slice_ids(previous)
    )

    def remaining(name):
        current = getattr(previous, name)
        if slices is None:
            return current
        if isinstance(current, UnavailableInput):
            return current
        if kind == "expectations" and name == "examination":
            return _record_owner.Record(
                (identity, verdict)
                for identity, verdict in current.items()
                if identity in projected
            )
        if kind == "product" and name == "acceptance":
            return _record_owner.Record(
                (identity, child)
                for identity, child in current.items()
                if identity in slices
            )
        if kind == "product" and name == "design" and current is not None:
            slice_parts = current.get("slices", _empty_owner.EMPTY)
            return _record_owner.Record(
                (
                    *(
                        (key, child)
                        for key, child in current.items()
                        if key != "slices"
                    ),
                    (
                        "slices",
                        _record_owner.Record(
                            (identity, child)
                            for identity, child in slice_parts.items()
                            if identity in slices
                        )
                        if isinstance(slice_parts, Mapping)
                        else slice_parts,
                    ),
                )
            )
        return current

    known = frozenset(
        (
            *projected,
            *(
                identity
                for name, spec in CANONICAL_PARTS
                if name != kind and spec.has_ids
                for identity in _ids(spec, remaining(name))
            ),
        )
    )
    source = _prior_references(previous)
    targets = _ReferenceTargets(
        known,
        slices,
        tuple(
            dict.fromkeys(
                (
                    *(source.unproduced_kinds if source is not None else ()),
                    *(
                        identity
                        for problem in decoded.shape_errors
                        if isinstance(problem, _ValueProblem)
                        for identity in problem.id_kinds
                    ),
                )
            )
        ),
        source.blocked if source is not None else frozenset(),
        source.defects if source is not None else (),
    )
    return (
        *(
            _references(ROLE_SCHEMAS[kind], payload, targets, kind)
            if current_uses
            else ()
        ),
    )


def _project_product_promises(payload, previous=None):
    """Describe the builder's retained/fresh IDs without issuing or interning."""
    product = previous.product if previous is not None else None
    if isinstance(product, UnavailableInput):
        return product
    prior = (product or _empty_owner.EMPTY).get("promises", ())
    unavailable = _unavailable(prior)
    if unavailable is not None:
        return unavailable
    facts = previous.facts if previous is not None else _empty_owner.EMPTY
    counters = previous.counters if previous is not None else _empty_owner.EMPTY
    last = counters if isinstance(counters, UnavailableInput) else counters.get("P", 0)

    def retain(state, retained):
        if isinstance(state, UnavailableInput):
            return state
        rows, last = state
        row, content, _ = retained
        old = _prior_row(PROMISE, row, prior, facts, content)
        if isinstance(old, UnavailableInput):
            return old
        identity = row.get("id") or (old or _empty_owner.EMPTY).get("id")
        if identity:
            return (*rows, _record_owner.Record((*row.items(), ("id", identity)))), last
        if isinstance(last, UnavailableInput):
            return last
        return (
            *rows,
            _record_owner.Record((*row.items(), ("id", f"P{last + 1}"))),
        ), last + 1

    result = reduce(
        retain,
        _retained_rows(payload.get("promises", ()), prior, facts, PROMISE),
        ((), last),
    )
    return result if isinstance(result, UnavailableInput) else result[0]


def product_promise_ids(payload, previous=None):
    rows = _project_product_promises(payload, previous)
    return (
        rows if isinstance(rows, UnavailableInput) else tuple(row["id"] for row in rows)
    )


def published_promise_content(previous, identity):
    """The published content of one promise, its stored text resolved through the facts, without identity and
    amendment; None when the promise is not published."""
    product = previous.product if previous is not None else None
    if not isinstance(product, Mapping):
        return None
    for row in product.get("promises", ()):
        if isinstance(row, Mapping) and row.get("id") == identity:
            resolved = expanded(PROMISE, row, previous.facts)
            return _content(
                {key: value for key, value in resolved.items() if key != "amendment"}
            )
    return None


def unauthorised_promise_change(previous, identity, value):
    """Refuse a change of a published promise's content that declares no amendment, so a narrowing cannot be silent.

    A restatement with the published content is accepted with or without flags. The rule makes a silent change
    impossible; it does not verify who authorised a declared one. A promise that is not published has no identity
    yet and is never refused here.
    """
    published = published_promise_content(previous, identity)
    if published is None or "amendment" in value:
        return ()
    proposed = _content(
        {key: item for key, item in value.items() if key != "amendment"}
    )
    if published == proposed:
        return ()
    return (
        Defect(
            "MissingFact: product.promises." + identity + ".amendment",
            identity
            + " is published, so the examiner judges its text as published. A change to it that declares no "
            "amendment would reach the examiner as a silent narrowing.",
            "Repeat the change with --amendment-authority TEXT and --amendment-reason TEXT, naming who authorised "
            "it; nwdes records the authority as typed and does not verify it.",
        ),
    )


def unauthorised_promise_retirement(previous, identity, amendment):
    """Refuse the removal of a published promise that declares no amendment: a retirement is a change to published
    authority, and the examiner must see it. A promise that is not published is never refused here."""
    if published_promise_content(previous, identity) is None or amendment is not None:
        return ()
    return (
        Defect(
            "MissingFact: product.promises." + identity + ".amendment",
            identity
            + " is published, so removing it retires a promise the examiner has seen. A retirement that declares "
            "no amendment would remove it from the examiner's promises unseen.",
            "Repeat the remove with --amendment-authority TEXT and --amendment-reason TEXT, naming who authorised "
            "the retirement; nwdes records the authority as typed and does not verify it.",
        ),
    )


def slice_promise_problems(row, known, path):
    references = row.get("promises", ())
    how = (
        "Cite existing Request promises with nwdes product slice add --promise P<n>; "
        "use nwdes product promise add for a justified Request promise, or split "
        "unrelated outcomes into a separate nwdes feature new."
    )
    if not references:
        return (
            Defect(
                "MissingFact: " + path + ".promises",
                "Every product slice must serve named promises of this Request's one value.",
                how,
            ),
        )
    if not isinstance(references, (tuple, list)):
        return ()
    return tuple(
        Defect(
            f"DanglingReference: {path}.promises {identity}",
            "This slice cites a promise not carried by this Request.",
            how,
        )
        for identity in references
        if isinstance(identity, str)
        and (identity not in known or _check(PROMISE_REFERENCE, identity, path))
    )


def _product_promise_problems(payload, previous):
    if not isinstance(payload, Mapping) or _check(
        PRODUCT.index["promises"], payload.get("promises", ()), "product.promises"
    ):
        return ()
    known = product_promise_ids(payload, previous)
    if isinstance(known, UnavailableInput):
        return ()
    rows = payload.get("slices", ())
    if _check(PRODUCT.index["slices"], rows, "product.slices"):
        return ()
    covered = frozenset(
        identity
        for row in rows
        if isinstance(row, Mapping) and isinstance(row.get("promises"), (tuple, list))
        for identity in row["promises"]
        if isinstance(identity, str)
    )
    return (
        *(
            defect
            for index, row in enumerate(rows)
            if isinstance(row, Mapping)
            for defect in slice_promise_problems(
                row, known, f"product.slices.{row.get('id', index + 1)}"
            )
        ),
        *(
            Defect(
                "UncoveredPromise: " + identity,
                "No product slice serves this Request promise.",
                "Link a slice with --promise "
                + identity
                + "; use nwdes product promise add for a justified promise, or split "
                "unrelated outcomes into a separate nwdes feature new.",
            )
            for identity in known
            if identity not in covered
        ),
    )


def _record_ids(handoff):
    return (
        *_ids(PRODUCT, handoff.product),
        *_ids(DESIGN, handoff.design),
        *_ids(EXPECTATIONS, handoff.expectations),
    )


def slice_ids(handoff):
    product = handoff.product
    if isinstance(product, UnavailableInput):
        return None
    rows = product.get("slices", ()) if isinstance(product, Mapping) else ()
    if isinstance(rows, UnavailableInput):
        return None
    return tuple(
        row["id"]
        for row in rows
        if isinstance(row, Mapping) and isinstance(row.get("id"), str)
    )


@dataclass(frozen=True)
class HandoffInput:
    """Keep produced identity units even when unrelated input checks refuse."""

    result: Built[Handoff] | Refused
    references: _ReferenceTargets | None
    raw: _record_owner.Record | None = None
    problems: _record_owner.Record = _empty_owner.EMPTY

    def part(self, name):
        if isinstance(self.result, Built):
            return getattr(self.result.value, name)
        if self.raw is None:
            return UnavailableInput(self.result.defects[0])
        if (problem := self.problems.get(name)) is not None:
            return UnavailableInput(problem)
        if name not in self.raw and name in ("request", "work", "facts", "counters"):
            return UnavailableInput(
                _missing_work()
                if name == "work"
                else _invalid("handoff." + name, "Required field is missing.", True)
            )
        value = self.raw.get(name)
        if name == "counters" and not isinstance(value, Mapping):
            return UnavailableInput(_invalid("counters", "Expected an object."))
        if name == "facts":
            if not isinstance(value, Mapping):
                return UnavailableInput(_invalid("facts", "Expected an object."))
            if not any(path.startswith("facts.") for path in self.problems):
                return value
            return InspectedFields(
                (
                    identity,
                    UnavailableInput(problem)
                    if (problem := self.problems.get("facts." + identity)) is not None
                    else text,
                )
                for identity, text in value.items()
            )
        spec = CANONICAL_SCHEMAS.get(name)
        if value is None and name not in ("request", "work"):
            return (
                _empty_owner.EMPTY
                if spec is not None and spec.kind == "table"
                else None
            )
        return _field_units(spec, value, name, self.problems)

    def record_parts(self):
        return _record_owner.Record(
            (name, self.part(name))
            for name in (
                "facts",
                "product",
                "design",
                "acceptance",
                "expectations",
                "charter",
                "examination",
                "outside",
            )
        )


def validate(handoff: Handoff):
    targets = handoff._references
    return checked(
        handoff,
        (
            *(
                defect
                for name, spec in CANONICAL_PARTS
                for defect in _references(spec, getattr(handoff, name), targets, name)
            ),
        ),
    )


def build_scope(kind, identity=None):
    if kind == "Project":
        return Built(Project())
    if (
        kind not in ("Feature", "Epic")
        or not isinstance(identity, str)
        or not IDENTIFIER.fullmatch(identity)
    ):
        return checked(
            None,
            (
                _invalid(
                    "--feature/--epic", "Use a lowercase id with digits and hyphens."
                ),
            ),
        )
    return Built(Feature(identity) if kind == "Feature" else Epic(identity))


def new(request, scope, size, value):
    defects = (
        *_check(TEXT, request, "--request"),
        *_check(WORK, {"size": size, "value": value}, "work"),
    )
    if defects:
        return checked(None, defects)
    request_id, facts, counters = intern(
        _empty_owner.EMPTY, _empty_owner.EMPTY, request
    )
    work, facts, counters = _build(
        WORK, {"size": size, "value": value}, None, facts, counters
    )
    return Built(Handoff(request_id, scope, work, counters, facts))


def prepare_feature(previous, request, scope, size, value):
    fields = (
        (TEXT, request, "--request"),
        (dict(WORK.members)["size"], size, "work.size"),
        (TEXT, value, "work.value"),
    )
    problems = tuple(
        defect
        for spec, raw, path in fields
        if raw is not None
        for defect in _check(spec, raw, path)
    )
    before = (
        (
            expanded(TEXT, previous.request, previous.facts),
            previous.work.get("size"),
            expanded(TEXT, previous.work.get("value"), previous.facts),
        )
        if previous is not None and isinstance(previous.work, Mapping)
        else None
    )
    different = (
        before is not None
        and not problems
        and _unavailable(before) is None
        and all(raw is not None for _, raw, _ in fields)
        and any(old != raw for (_, raw, _), old in zip(fields, before, strict=True))
    )
    defects = (
        *problems,
        *(
            (
                Defect(
                    "FeatureExists: " + getattr(previous.scope, "id", "project"),
                    "The existing request, size or work value differs.",
                    "Use work set, rework set or role verbs to change the existing feature.",
                ),
            )
            if different
            else ()
        ),
    )
    return checked(
        PreparedHandoff(
            lambda: (
                Built(previous)
                if previous is not None
                else new(request, scope, size, value)
            )
        ),
        defects,
    )


ENVELOPE_FIELDS = record(
    ("outcome", "diagnostic"),
    outcome=_spec_builders_owner.enum("accepted", "rejected", "indeterminate"),
    diagnostic=STRING,
)


@dataclass(frozen=True)
class _RoleApplication:
    kind: str
    slice: str | None = None
    action: str = "apply"


@dataclass(frozen=True)
class RoleInput:
    """Retain inspectable payload alongside envelope defects for independent checks."""

    payload: object
    outcome: object
    defects: tuple[Defect, ...]
    absent_references: tuple[TableReference, ...] = ()
    shape_errors: tuple[Defect, ...] = ()


@dataclass(frozen=True)
class InvocationRefused(Refused):
    output: RoleInput | None = None


def _not_accepted_remedy(kind):
    """The HOW of a refused non-accepted output. An examine close publishes only with --outcome accepted."""
    if kind == "examine":
        return (
            "Close with --outcome accepted: nwdes publishes the outcome the verdicts derive. "
            "To change it, change a verdict first."
        )
    return "Resolve the role's diagnostic, record corrected values with its verbs and close with --outcome accepted."


def inspect_output(  # noqa: PLR0913 - the coverage rule values are a declared input the design decision reads as a value
    kind, data, *, policy=None, resolution=_empty_owner.EMPTY, size=None, rules
):
    parsed = parse_json(data, kind)
    if isinstance(parsed, Refused):
        return RoleInput(None, None, parsed.defects)
    envelope = parsed.value
    if not isinstance(envelope, Mapping):
        return RoleInput(
            None,
            None,
            (_invalid(kind, "Expected the outcome, diagnostic, payload envelope."),),
        )
    outcome = envelope.get("outcome")
    defects = (
        *_check(
            ENVELOPE_FIELDS,
            {name: child for name, child in envelope.items() if name != "payload"},
            kind,
        ),
        *(
            (
                _invalid(
                    kind + ".payload", "Required envelope payload is missing.", True
                ),
            )
            if "payload" not in envelope
            else ()
        ),
        *(
            (
                _invalid(
                    kind + ".payload", "A non-accepted output requires null payload."
                ),
            )
            if outcome in ("rejected", "indeterminate")
            and envelope.get("payload") is not None
            else ()
        ),
        *(
            (
                Defect(
                    f"RoleNotAccepted: {kind}",
                    str(envelope.get("diagnostic", "")),
                    _not_accepted_remedy(kind),
                ),
            )
            if outcome in ("rejected", "indeterminate")
            else ()
        ),
        *(
            (_invalid(kind, "Unknown output kind."),)
            if kind not in ROLE_SCHEMAS
            else ()
        ),
    )
    path = kind + ".payload" if kind == "examine" else kind
    normalized = normalize_input(ROLE_SCHEMAS.get(kind), envelope.get("payload"), path)
    shape = (
        (
            *_check(
                asked_schema(kind, ROLE_CHECKS[kind], policy), normalized.value, path
            ),
            *(_design_requirements(normalized.value) if kind == "design" else ()),
            *(
                _design_obligations(
                    normalized.value, policy, resolution, size, rules=rules
                )
                if kind == "design" and policy is not None
                else ()
            ),
        )
        if kind in ROLE_SCHEMAS and outcome == "accepted"
        else ()
    )
    return RoleInput(
        normalized.value, outcome, defects, normalized.absent_references, shape
    )


def _expectation_set_problems(previous, action):
    """Revise needs a fixed set; a fixed row never changes, see _expectation_row_problems."""
    return (
        (
            Defect(
                "MissingFact: expectations",
                "No expectation set has been fixed.",
                "Apply the first expectation set before revising it.",
            ),
        )
        if action == "revise" and previous.expectations is None
        else ()
    )


_EXPECTATION_TEXT_FIELDS = ("text", "lacuna", "needs")


def _row_content(row, resolve):
    """What a row says, so a row is kept only when nothing it says changed.

    `blocking` is absent for a blocking row and `isolated` for a sequential one; an absent
    flag reads as its default, so a row that states the default is the same row.
    """
    return (
        tuple(sorted(row.get("promises", ()))),
        tuple(resolve(row.get(name)) for name in _EXPECTATION_TEXT_FIELDS),
        row.get("blocking", "yes"),
        row.get("isolated", "no"),
    )


def _fact_text(facts):
    return lambda value: None if value is None else facts.get(value, value)


def _lacuna_given(row):
    lacuna = row.get("lacuna")
    return isinstance(lacuna, str) and lacuna.strip() != ""


def _readable(row, resolve):
    """A published row whose texts resolve to text can be compared; a damaged one cannot.

    A damaged previous row is unavailable, so the checks that read it stay silent while the
    healthy rows still answer for themselves.
    """
    texts = [resolve(row.get(name)) for name in _EXPECTATION_TEXT_FIELDS]
    return all(
        value is None or isinstance(value, str) for value in texts
    ) and isinstance(texts[0], str)


def _withdrawable(previous, identity):
    """A fixed row leaves the set only with the current verdict unmet as expectation_defect."""
    verdict = (previous.examination or {}).get(identity) or {}
    return verdict.get("verdict") == "unmet" and verdict.get("class") == (
        "expectation_defect"
    )


def _expectation_row_problems(previous, payload):
    """Fixed rows are append-only; a new or changed row states a lacuna.

    A row keeps its id and its content until it is withdrawn. A row without an id takes the
    next expectation number, which the counter keeps monotone. Pure over its inputs.
    """
    kept = {row["id"]: row for row in (previous.expectations or {}).get("rows", ())}
    resolve_fact = _fact_text(previous.facts)
    stated = {}
    issued = previous.counters.get("E", 0)
    for row in payload.get("rows", ()):
        identity = row.get("id")
        if identity is None:
            issued += 1
            identity = f"E{issued}"
        stated[identity] = row
    problems = []
    for identity, row in stated.items():
        if not _readable(row, _same):
            continue
        before = kept.get(identity)
        if before is None:
            if not _lacuna_given(row):
                problems.append(
                    Defect(
                        "EmptyLacuna: " + identity,
                        f"The expectation row {identity} states no lacuna. WHY: without a lacuna the row repeats the oracle of its promise.",
                        "Say what the oracle of its promise does not see, with nwdes expectations row add --lacuna TEXT; a lacuna is required for each new or changed row.",
                    )
                )
        elif _readable(before, resolve_fact) and _row_content(
            row, _same
        ) != _row_content(before, resolve_fact):
            problems.append(_row_rewritten(identity))
    for identity, before in kept.items():
        if (
            identity not in stated
            and _readable(before, resolve_fact)
            and not _withdrawable(previous, identity)
        ):
            problems.append(_row_rewritten(identity))
    return tuple(problems)


SOURCE_PACKAGES = (
    "nwcore",
    "nwdes",
    "nwexpress",
    "nwuiexpress",
    "nwwork",
    "codefact",
    "nwave_ai",
)


def source_blind_row_problems(values):
    """The refusal of a row whose text or lacuna names repository source (A30): the examiner judges from the user's side.

    A path, a production symbol, a test id or a repository module in the row's text or lacuna points the examination at
    the implementation; the verb refuses it when the PO adds the row, one defect per field that names source. Pure.
    """
    problems = []
    for name in ("text", "lacuna"):
        value = values.get(name)
        found = (
            _source_leaks_owner.source_leaks(value, SOURCE_PACKAGES)
            if isinstance(value, str)
            else ()
        )
        if found:
            problems.append(
                Defect(
                    "SourceBlind: --" + name,
                    f"The expectation's --{name} names repository source: {', '.join(found)}. "
                    "WHY: the examiner judges from the user's side and reads no source; a row that names a path, a symbol, "
                    "a test id or a module points the examination at the implementation (ADR-CORE-004 A30).",
                    f"Restate --{name} as the behaviour a user sees, without the file, folder, symbol, module or test name, "
                    "then rerun nwdes expectations row add with the restated text.",
                )
            )
    return tuple(problems)


def _same(value):
    return value


def _row_rewritten(identity):
    return Defect(
        "RowRewritten: " + identity,
        f"The fixed row {identity} changed or left the set. WHY: fixed rows are append-only; a row's content stays identical once published.",
        f"Keep {identity} unchanged. It may leave the set only after its current verdict is unmet as expectation_defect; otherwise add a new row with nwdes expectations row add.",
    )


def _expectation_subjects(previous, decoded):
    """Coverage reads each public promise and every produced citing list."""
    if decoded.outcome != "accepted":
        return []
    payload = _field_units(
        EXPECTATIONS,
        decoded.payload,
        "expectations",
        _record_owner.Record(
            (problem.path, problem)
            for problem in decoded.shape_errors
            if isinstance(problem, _ValueProblem)
        ),
    )
    product = previous.product
    if not isinstance(payload, Mapping) or not isinstance(product, Mapping):
        return []
    rows = payload.get("rows", ())
    promises = product.get("promises", ())
    if not isinstance(rows, (tuple, list)) or not isinstance(promises, (tuple, list)):
        return []
    if any(
        not isinstance(row, Mapping)
        or _unavailable(row.get("promises", ())) is not None
        for row in rows
    ):
        return []
    cited = frozenset(identity for row in rows for identity in row.get("promises", ()))
    return [
        RuleSubject("promise", "promise", {"id": promise["id"], "cited": cited})
        for promise in promises
        if _unavailable(promise) is None
    ]


def _expectation_coverage(previous, decoded, *, rules):
    return tuple(
        _word(failure)
        for failure in gate(rules, _expectation_subjects(previous, decoded))
    )


EXAMINATION_RECORD_HOW = (
    "record each observation with nwdes examine observation add, "
    "cite it with nwdes examine verdict set --observation "
    "and run nwdes examine close."
)


def uncited_verdict(expectation):
    return Defect(
        "UncitedVerdict: " + str(expectation),
        "A verdict rests on evidence the examiner recorded, but this verdict cites no observation.",
        EXAMINATION_RECORD_HOW,
    )


def examination_verdicts(payload):
    observations = {row["id"]: row["text"] for row in payload["observations"]}
    return _record_owner.Record(
        (expectation, _record_owner.Record(_published_fields(verdict, observations)))
        for expectation, verdict in payload["verdicts"].items()
    )


def _published_fields(verdict, observations):
    if verdict.get("verdict") == "not_examined" and "observations" not in verdict:
        return tuple(verdict.items())
    return (
        *((name, value) for name, value in verdict.items() if name != "observations"),
        (
            "observations",
            tuple(
                dict.fromkeys(
                    observations[identity] for identity in verdict["observations"]
                )
            ),
        ),
    )


def _observation_subjects(payload):
    verdicts = payload.get("verdicts", _empty_owner.EMPTY)
    if not isinstance(verdicts, Mapping):
        return []
    observations = payload.get("observations", ())
    recorded = (
        frozenset(
            row["id"]
            for row in observations
            if isinstance(row, Mapping) and isinstance(row.get("id"), str)
        )
        if isinstance(observations, (tuple, list))
        else None
    )
    return [
        *(
            RuleSubject(
                "examination",
                "verdict",
                {
                    "identity": identity,
                    "unexamined": verdict.get("verdict") == "not_examined",
                    "cited": bool(verdict.get("observations")),
                },
            )
            for identity, verdict in verdicts.items()
            if isinstance(verdict, Mapping)
        ),
        *(
            RuleSubject(
                "examination",
                "citation",
                {"identity": identity, "citation": citation, "recorded": recorded},
            )
            for identity, verdict in verdicts.items()
            if recorded is not None and isinstance(verdict, Mapping)
            for citation in verdict.get("observations", ())
            if isinstance(citation, str)
        ),
    ]


def examination_observation_problems(payload, *, rules):
    return tuple(
        _word(failure) for failure in gate(rules, _observation_subjects(payload))
    )


def _examination_subjects(previous, decoded):
    fixed = previous.expectations
    missing = [RuleSubject("examination", "fixed", {"fixed": fixed})]
    if decoded.outcome != "accepted" or not isinstance(decoded.payload, Mapping):
        return missing
    rows = (
        ()
        if fixed is None
        else fixed.get("rows", ())
        if isinstance(fixed, Mapping)
        else fixed
    )
    if not isinstance(rows, (tuple, list)):
        return missing
    known = frozenset(row["id"] for row in rows if _unavailable(row) is None)
    payload = decoded.payload.get("verdicts", _empty_owner.EMPTY)
    if not isinstance(payload, Mapping):
        return missing
    return [
        *missing,
        *(
            RuleSubject(
                "examination", "expectation-row", {"id": row["id"], "verdicts": payload}
            )
            for row in rows
            if _unavailable(row) is None
        ),
        *(
            RuleSubject(
                "examination", "verdict-name", {"identity": identity, "known": known}
            )
            for identity in payload
            if _unavailable(rows) is None
        ),
        *_observation_subjects(decoded.payload),
    ]


def _examination_problems(previous, decoded, *, rules):
    return tuple(
        _word(failure)
        for failure in gate(rules, _examination_subjects(previous, decoded))
    )


def previous_answers(examination, facts):
    """The earlier answer of each row of a published examination: its verdict and the texts of its observations (A28).

    Pure over the published examination and its facts; the re-walk round reads the previous answers through it, and so does
    the replay of a measured close, so both bind the same answers.
    """
    return {
        identity: {
            "verdict": verdict.get("verdict"),
            "observations": tuple(
                (facts or {}).get(reference, reference)
                for reference in verdict.get("observations", ())
            ),
        }
        for identity, verdict in (examination or {}).items()
    }


def row_evidence(handoff_value):
    """The files each expectation row's evidence rests on (A28), by row id; None where the evidence cannot be derived.

    A promise maps to a test through the acceptance rows that cover it with a Tested disposition (the oracle's
    obligation-to-test citation). Its files are those tests plus the oracle, supports and targets of each slice that
    serves it or whose public oracle cites it. A promise with no tested obligation cannot be mapped to a test, so a
    row citing it, or a row with no promise, has undecidable evidence: a touch on it cannot be decided.
    """
    product = handoff_value.product or _empty_owner.EMPTY
    design = (handoff_value.design or _empty_owner.EMPTY).get(
        "slices"
    ) or _empty_owner.EMPTY
    acceptance = handoff_value.acceptance or _empty_owner.EMPTY
    files_of: dict[str, set[str]] = {}
    tested: set[str] = set()
    for intent in product.get("slices", ()):
        identity = intent["id"]
        slice_design = design.get(identity) or _empty_owner.EMPTY
        base = {
            path
            for path in (
                slice_design.get("oracle"),
                *slice_design.get("supports", ()),
                *(row["path"] for row in slice_design.get("targets", ())),
            )
            if path
        }
        served = set(intent.get("promises", ())) | set(
            (slice_design.get("public_oracle") or _empty_owner.EMPTY).get(
                "promises", ()
            )
        )
        tests: dict[str, set[str]] = {}
        for row in acceptance.get(identity, ()):
            path = (row.get("disposition") or _empty_owner.EMPTY).get("test_path")
            for promise in row.get("covers", ()):
                if path:
                    tests.setdefault(promise, set()).add(path)
        tested.update(tests)
        for promise in served | set(tests):
            found = files_of.setdefault(promise, set())
            if promise in served:
                found |= base
            found |= tests.get(promise, set())
    evidence = {}
    for row in (handoff_value.expectations or _empty_owner.EMPTY).get("rows", ()):
        promises = row.get("promises", ())
        decidable = bool(promises) and all(promise in tested for promise in promises)
        evidence[row["id"]] = (
            frozenset().union(*(files_of[promise] for promise in promises))
            if decidable
            else None
        )
    return evidence


def examination_outcome(verdicts, accepted=(), expectations=None, outside=None):
    """Derive the outcome of a constructed verdict set, never judge its evidence, and store nothing.

    The rule is nwcore's (nwcore.examine.examination_outcome) over the must rows: a should row never decides
    (A27), and a floor finding among the outside items rejects (A29). A waived capture gap, whether its copy is in
    the closed verdict or the owner accepted it at the last allowed examination (``accepted``), contributes nothing.
    The outcome is derived at read time and never stored, so a published record is read by the same rule every time.
    """
    return _examination_outcome_owner.examination_outcome(
        verdicts, accepted, _should_ids(expectations), _floor_ids(outside)
    )


def examination_decision(verdicts, accepted=(), expectations=None, outside=None):
    """The outcome and whether the examination counts a round (A27): an indeterminate examination caused by a must row not examined counts none."""
    should, floors = _should_ids(expectations), _floor_ids(outside)
    return (
        _examination_outcome_owner.examination_outcome(
            verdicts, accepted, should, floors
        ),
        _examination_outcome_owner.counts_a_round(verdicts, accepted, should, floors),
    )


def binding_verdicts(verdicts, expectations=None):
    """The verdicts of the must rows: the rows the outcome, the observation gap guidance and the waivers act on."""
    should = frozenset(_should_ids(expectations))
    return _record_owner.Record(
        (identity, row) for identity, row in verdicts.items() if identity not in should
    )


def residual_lines(verdicts, expectations=None, facts=None):
    """The card, residual-risk and waived lines an examination prints (A27); a should row never blocks.

    A waived row, of either level, is residual risk printed with the owner's name and coverage, because the waiver is
    what accepts it. A published text, reason or waiver field is a fact reference, read through the record's facts.
    """

    def text(value):
        return (facts or {}).get(value, value)

    lines = []
    for row in _expectation_rows(expectations):
        identity = row.get("id")
        if identity not in verdicts:
            continue
        verdict = verdicts[identity]
        level = "should" if row.get("blocking") == "no" else "must"
        if "waiver" in verdict:
            waiver = verdict["waiver"]
            lines.append(
                f"RESIDUAL RISK {identity} ({level}, waived by {text(waiver['by'])}, "
                f"coverage: {text(waiver['coverage'])}): {text(waiver['reason'])}"
            )
        elif level == "should" and verdict["verdict"] == "unmet":
            lines.append(
                f"CARD {identity} (should, unmet {verdict['class']}): a proposal for the user, never an obligation; it does not block."
            )
        elif level == "should" and verdict["verdict"] == "not_examined":
            lines.append(
                f"RESIDUAL RISK {identity} (should, not examined): {text(verdict['reason'])}"
            )
    return tuple(lines)


def examination_line(examination, outside, expectations, iteration, facts):
    """The examination line of a feature's latest published examination (ADR-CORE-004 A33).

    The verdicts are the handoff's published examination, the notes and floor findings its published outside items, and the
    iteration the number of examinations the examine rounds record counts. A published reason and waiver author are fact
    references, read through the handoff's facts, as the residual lines read them. The re-walk history, written by slice
    X2 into the examine rounds record, sits in the outside items under `rewalk`. Pure over its arguments.
    """
    outside = outside or {}
    metrics = ExaminationMetrics.of(
        iteration=iteration,
        verdicts=_read_facts(examination, facts or {}),
        should_ids=_should_ids(expectations),
        notes=outside.get("notes", ()),
        findings=outside.get("findings", ()),
    )
    return metrics.line(ExaminationRewalk.of(outside))


def _read_facts(verdicts, facts):
    """The verdicts with their reason and waiver author read through the facts; a value the facts do not hold is kept as written."""
    read = {}
    for identity, verdict in verdicts.items():
        row = dict(verdict)
        if "reason" in row:
            row["reason"] = facts.get(row["reason"], row["reason"])
        if "waiver" in row:
            waiver = dict(row["waiver"])
            waiver["by"] = facts.get(waiver["by"], waiver["by"])
            row["waiver"] = waiver
        read[identity] = row
    return read


def _expectation_rows(expectations):
    if not isinstance(expectations, Mapping):
        return ()
    return tuple(
        row for row in expectations.get("rows", ()) if isinstance(row, Mapping)
    )


def _should_ids(expectations):
    return tuple(
        row["id"]
        for row in _expectation_rows(expectations)
        if row.get("blocking") == "no"
    )


def _floor_ids(outside):
    if not isinstance(outside, Mapping):
        return ()
    return tuple(
        f"F{number}" for number, _ in enumerate(outside.get("findings", ()), 1)
    )


def _published_outside(payload):
    """The outside items of one closing draft, ready to publish; a finding takes its observation's text. None when there are none."""
    notes = tuple(dict(note) for note in payload.get("notes", ()))
    findings = tuple(payload.get("findings", ()))
    if not notes and not findings:
        return None
    texts = {row["id"]: row["text"] for row in payload.get("observations", ())}
    return {
        "notes": notes,
        "findings": tuple(
            {**dict(finding), "observation": texts[finding["observation"]]}
            for finding in findings
        ),
    }


def accepted_gap_rows(examination, waivers):
    """The identities of the unmet observation gaps of a closed examination that the owner's waivers cover.

    Only a gap row that carries no copy of a waiver can be accepted later: a row that carries its copy is
    already covered by the verdict itself. Pure over the published examination and the published waivers.
    """
    if not isinstance(examination, Mapping) or not isinstance(waivers, Mapping):
        return ()
    return tuple(
        identity
        for identity, row in examination.items()
        if identity in waivers
        and row.get("verdict") == "unmet"
        and row.get("class") == "observation_gap"
    )


def _reason_text(row, facts):
    """The text of a verdict's reason: a published reason is a fact reference, read through the record's facts."""
    if "reason" not in row:
        return None
    return (facts or {}).get(row["reason"], row["reason"])


def _waivable_row(row, facts):
    return _examination_outcome_owner.waivable(row, _reason_text(row, facts))


def accept_waiver_problems(identity, examination, facts=None):
    """The refusal of a waiver at the last allowed examination for a row the owner cannot accept (A27).

    At the last allowed examination a waiver accepts the examination, so it must answer a row the examination left
    unanswered: an unmet observation gap, or a must row not examined for the reason unobservable. Any other row is
    repaired, never waived. Pure.
    """
    row = examination.get(identity) if isinstance(examination, Mapping) else None
    if row is not None and _waivable_row(row, facts):
        return ()
    waivable = sorted(
        name
        for name, found in (
            examination.items() if isinstance(examination, Mapping) else ()
        )
        if _waivable_row(found, facts)
    )
    state = (
        "is not a row of the last examination"
        if row is None
        else "is " + _verdict_words(row)
    )
    return (
        Defect(
            "WaiverNotAdmitted: waiver " + identity,
            f"The last allowed examination is accepted by waiving its waivable rows, and {identity} {state}. "
            "WHY: a waiver answers an unmet observation gap, or a must row the examiner could not observe for the reason "
            "unobservable; a product violation, an oracle gap, an expectation defect or any other reason is repaired, and a row "
            "that is met has no gap to waive.",
            "Waive only a waivable row"
            + (
                f" ({', '.join(waivable)})"
                if waivable
                else " (this examination has none)"
            )
            + " with nwdes expectations waiver add --row ID --by OWNER --reason TEXT --coverage TEXT; "
            "repair every other row or choose a longer examine level.",
        ),
    )


def waiver_row_problems(identity, examination, facts=None):
    """The refusal of a waiver on a row the examiner did not observe for a reason the owner may not waive (A27).

    A not_examined row is waivable only for the reason unobservable, at any level; any other reason is refused here, at
    the add. A row with any other verdict keeps the existing rule: a waiver of an answered or repaired row is inert. Pure.
    """
    row = examination.get(identity) if isinstance(examination, Mapping) else None
    if row is None or row.get("verdict") != "not_examined" or _waivable_row(row, facts):
        return ()
    return (
        Defect(
            "WaiverNotAdmitted: waiver " + identity,
            f"{identity} was not examined for the reason {_reason_text(row, facts)!r}. "
            "WHY: the owner waives a must row the examiner could not observe only for the reason unobservable; "
            "another reason is a gap to close, not a waiver.",
            f"Supply the missing capability and examine again: nwdes examine verdict set --expectation {identity} "
            "--verdict met or unmet. If the row cannot be observed from outside, declare it with "
            f"--verdict not_examined --reason unobservable, then waive it with nwdes expectations waiver add --row {identity} "
            "--by OWNER --reason TEXT --coverage TEXT.",
        ),
    )


def observation_gap_rows(verdicts):
    """The unmet, not yet waived rows that make an indeterminate examination indeterminate through observation gaps.

    Empty unless the derived outcome is indeterminate, at least one row is unmet and not waived, and every such
    unmet row is observation_gap. Rows that are not_examined do not change this: they still make the outcome
    indeterminate, and their own text stays as it is. Pure: it reads the verdicts and derives nothing new.
    """
    if examination_outcome(verdicts) != "indeterminate":
        return ()
    unmet = tuple(
        identity
        for identity in sorted(verdicts)
        if verdicts[identity]["verdict"] == "unmet"
        and "waiver" not in verdicts[identity]
    )
    if not unmet or any(
        verdicts[identity].get("class") != "observation_gap" for identity in unmet
    ):
        return ()
    return unmet


def observation_gap_guidance(verdicts, scope, last=False):
    """The lines that tell the owner what an observation gap means and the honest ways forward.

    The observation could not be made, so nothing shows the product failed. The owner observes each row
    again or records a waiver; only the owner decides a waiver, and the record keeps who and why. The
    printed commands carry scope, the feature or epic flag the examination was run with. At the last
    allowed examination (``last``) no examination is left, so the waiver itself accepts the examination and
    the lines name only that way. Empty unless observation_gap_rows names rows. Pure.
    """
    rows = observation_gap_rows(verdicts)
    if not rows:
        return ()
    named = ", ".join(rows)
    lines = [
        f"OBSERVATION GAP {named}: the observation could not be made; nothing shows that the product failed. "
        "WHY: an examination that cannot observe a row cannot judge it, so it stays indeterminate; it is not a rejection."
    ]
    if last:
        lines.append(
            "THIS IS THE LAST ALLOWED EXAMINATION: no examination is left in which a waiver could count, "
            "so the owner accepts it by waiving every gap row."
        )
    else:
        for row in rows:
            lines.append(
                f"HOW observe {row}: nwdes prompt --role nw-user-examiner --task examine, then record its verdict "
                f"with nwdes examine verdict set --expectation {row} --verdict met or unmet."
            )
    lines.append(
        "HOW accept as the owner, run these commands in order:"
        if last
        else "HOW waive as the owner, run these commands in order:"
    )
    lines.append(f"  nwdes expectations open {scope} --from-current")
    lines.extend(
        f"  nwdes expectations waiver add {scope} --row {row} --by OWNER --reason TEXT --coverage TEXT"
        for row in rows
    )
    lines.append(
        f"  nwdes expectations close {scope} --outcome accepted --diagnostic TEXT --revise"
    )
    if not last:
        lines.append("then examine again.")
    lines.append(
        "ONLY THE OWNER decides a waiver; the record keeps who (--by) and why (--reason). "
        "Do not waive it yourself, and do not waive it from the examiner role."
    )
    return tuple(lines)


def not_examined_guidance(verdicts, expectations, facts, scope, last=False):
    """The lines that tell the owner how to proceed past a must row the examiner did not examine (A27).

    Only the reason unobservable admits a waiver, so that reason alone gets the owner's waiver verbs. Any other reason is a
    gap to close: the capability is supplied and the row is recorded again. A row a waiver copy already answers is not
    listed, and a should row is residual risk, not guidance. Empty unless such a row exists. Pure.
    """
    should = frozenset(_should_ids(expectations))
    lines = []
    for identity in sorted(verdicts):
        row = verdicts[identity]
        if (
            identity in should
            or row.get("verdict") != "not_examined"
            or "waiver" in row
        ):
            continue
        reason = _reason_text(row, facts)
        if _examination_outcome_owner.waivable(row, reason):
            lines.append(
                f"NOT EXAMINED {identity} (must, reason unobservable): the examiner could not observe it, and only that "
                "reason admits a waiver (ADR-CORE-004 A27)."
            )
            if last:
                lines.append(
                    f"THIS IS THE LAST ALLOWED EXAMINATION: the owner's waiver of {identity} accepts the examination; "
                    "no examination is left."
                )
            lines.append("HOW waive as the owner, run these commands in order:")
            lines.append(f"  nwdes expectations open {scope} --from-current")
            lines.append(
                f"  nwdes expectations waiver add {scope} --row {identity} --by OWNER --reason TEXT --coverage TEXT"
            )
            lines.append(
                f"  nwdes expectations close {scope} --outcome accepted --diagnostic TEXT --revise"
            )
            if not last:
                lines.append("then examine again.")
            lines.append(
                "ONLY THE OWNER decides a waiver; the record keeps who (--by) and why (--reason)."
            )
        else:
            lines.append(
                f"NOT EXAMINED {identity} (must, reason {reason!r}): this reason is not waivable; only the reason "
                "unobservable admits a waiver (ADR-CORE-004 A27)."
            )
            lines.append(
                f"HOW supply the missing capability, then examine again: record the row with nwdes examine verdict set "
                f"--expectation {identity} --verdict met or unmet --observation O<n>, then nwdes prompt --role "
                "nw-user-examiner --task examine."
            )
    return tuple(lines)


def waiver_problems(payload):
    """A waiver names a row of the revised set: a waiver for any other row has nothing to waive.

    The waivers are keyed by row id, so one waiver per row holds by construction. Pure over the payload.
    """
    if not isinstance(payload, Mapping):
        return ()
    waivers = payload.get("waivers", _empty_owner.EMPTY)
    if not isinstance(waivers, Mapping) or not waivers:
        return ()
    known = frozenset(
        row.get("id") for row in payload.get("rows", ()) if isinstance(row, Mapping)
    )
    return tuple(
        Defect(
            "DanglingReference: expectations.waivers." + identity,
            f"The waiver names {identity}, which is not an expectation row of this set. WHY: a waiver waives a row the examiner judged; a row outside the set has nothing to waive.",
            f"Remove the waiver with nwdes expectations waiver remove --row {identity}, or waive a row that is in the set.",
        )
        for identity in waivers
        if identity not in known
    )


def snapshot_waivers(verdicts, waivers):
    """Each verdict carries the waiver it closed with; only an unmet observation_gap can carry one.

    The copy comes from the expectations part when the examination closes. A copy seeded into a
    reopened draft is replaced, and a waiver added or removed later changes no closed verdict. Pure.
    """
    return _record_owner.Record(
        (identity, _with_snapshot(row, waivers.get(identity)))
        for identity, row in verdicts.items()
    )


def _with_snapshot(row, waiver):
    kept = tuple((name, value) for name, value in row.items() if name != "waiver")
    waivable = _examination_outcome_owner.waivable(row, row.get("reason"))
    if waiver is None or not waivable:
        return _record_owner.Record(kept)
    return _record_owner.Record((*kept, ("waiver", waiver)))


def waiver_notices(examination, waivers):
    """A waiver the closed verdict cannot take is said at close: it changes nothing and says so."""
    if not isinstance(examination, Mapping):
        return ()
    return tuple(
        f"The waiver of {identity} is inert: only an unmet observation_gap verdict can be waived, and {identity} is {_verdict_words(examination[identity])}. HOW: remove it with nwdes expectations waiver remove --row {identity}, or leave it: it changes nothing."
        for identity in waivers
        if identity in examination and "waiver" not in examination[identity]
    )


def _verdict_words(row):
    return row["verdict"] + (" " + row["class"] if row.get("class") else "")


def examination_close_refusal(draft, outcome, diagnostic, scope, expectations=None):
    """The refusal of an examine close that asks for an outcome nwdes does not publish.

    An examination publishes whatever its verdicts derive: a close with --outcome accepted
    publishes that derived outcome and prints it. A close asking for another outcome is refused
    here, naming the outcome the verdicts derive and the one close that publishes it. The
    author's supplied diagnostic is carried in the refusal, never dropped. When the derived
    outcome is indeterminate only through observation gaps, the HOW also carries the owner's
    observe and waiver path from observation_gap_guidance; the examiner must not change those
    rows to met on its own. The scope flag is the feature or epic the examination ran with.
    """
    derived = examination_outcome(
        draft.get("verdicts") or {},
        (),
        expectations,
        {"findings": draft.get("findings", ())},
    )
    why = (
        f"--outcome {outcome} was given; nwdes publishes only the outcome the verdicts derive, "
        f"and the verdicts derive {derived}."
    )
    if diagnostic:
        why += " The author's diagnostic, verbatim, one quoted line per row:" + "".join(
            f"\n  | {line}" for line in diagnostic.splitlines()
        )
    how = (
        "Close with --outcome accepted. nwdes publishes the outcome the verdicts derive, "
        f"which is {derived}, and prints it as the last line of the close output. To change that outcome, "
        "change a verdict first: met, unmet or not_examined."
    )
    guidance = observation_gap_guidance(
        binding_verdicts(draft.get("verdicts") or {}, expectations), scope
    )
    if guidance:
        how += "\n" + "\n".join(guidance)
    return Defect("RoleNotAccepted: examine", why, how)


def _covers_prefix_defects(payload, slice, retained, held):
    """Covers of an added or changed acceptance row name a promise; a retained row keeps its stored covers.

    A law or test the design holds is bound through the row's obligation slots, so naming one in covers
    is refused by name. An L or T id the design does not hold is refused by the reference check alone, so
    one fault is one block; any other non-promise prefix is refused here. Pure.
    """
    kept = list(retained)
    return tuple(
        Defect(
            f"UnknownCoverPrefix: acceptance.{slice}[{index}].covers {identity}",
            f"{identity} is not a P record; covers of a row the draft adds or changes name promises only.",
            "Replace it with the P id of the promise it covers, and bind design laws and tests with --obligation KEY.",
        )
        for index, row in enumerate(
            payload if isinstance(payload, (tuple, list)) else ()
        )
        if isinstance(row, Mapping) and _content(row) not in kept
        for identity in _sequence(row.get("covers"))
        if isinstance(identity, str)
        and identity[:1] != "P"
        and (identity[:1] not in ("L", "T") or identity in held)
    )


def _output_problems(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    application: _RoleApplication,
    decoded,
    references,
    previous=None,
    resolution=_empty_owner.EMPTY,
    *,
    rules,
):
    kind, slice = application.kind, application.slice
    spec = ROLE_SCHEMAS.get(kind)
    expectation_problems = (
        _expectation_coverage(previous, decoded, rules=rules)
        if kind == "expectations" and previous is not None
        else ()
    )
    examination_problems = (
        _examination_problems(previous, decoded, rules=rules)
        if kind == "examine" and previous is not None
        else ()
    )
    if spec is None or decoded.outcome != "accepted":
        return (*decoded.defects, *expectation_problems, *examination_problems)
    payload = decoded.payload
    supplied_ids = _record_locations(spec, payload, kind)
    return (
        *decoded.defects,
        *decoded.shape_errors,
        *expectation_problems,
        *examination_problems,
        *(
            _covers_prefix_defects(
                payload,
                slice,
                _retained_contents(previous, slice),
                frozenset(
                    record["id"]
                    for record, _ in _coverage_records(_part_of(previous, "design"))
                ),
            )
            if kind == "acceptance"
            else ()
        ),
        *(
            _obligation_defects(
                _part_of(previous, "design"),
                previous,
                {
                    **_mapping(_part_of(previous, "acceptance")),
                    slice: payload,
                },
                slice,
                resolution,
            )
            if kind == "acceptance" and previous is not None
            else ()
        ),
        *(_product_reference_checks(payload) if kind == "product" else ()),
        *(
            _product_promise_problems(payload, previous)
            if kind == "product" and application.action != "slice set"
            else ()
        ),
        *(
            _slice_problems(slice, references, required=True)
            if kind == "acceptance"
            else ()
        ),
        *(
            (
                *(
                    _identity_defects(spec, payload, references, kind)
                    if supplied_ids
                    else ()
                ),
                *(
                    tuple(
                        replace(
                            defect,
                            how=f"Re-run nw-acceptance-designer for {slice} using the current handoff and generated acceptance schema; submit only current assigned identities.",
                        )
                        if kind == "acceptance"
                        and defect.what.startswith("DanglingReference:")
                        else defect
                        for defect in _references(spec, payload, references, kind)
                    )
                    if kind not in ("product", "examine")
                    else ()
                ),
                *_table_reference_defects(decoded.absent_references, references),
            )
            if references is not None
            else ()
        ),
        *(
            (
                *(
                    _ownership_defects(
                        spec,
                        payload,
                        previous,
                        kind,
                        decoded.shape_errors,
                        references=_prior_references(previous),
                    )
                    if supplied_ids
                    else ()
                ),
                *_future_reference_checks(previous, kind, decoded),
            )
            if previous is not None
            else ()
        ),
    )


def check_output(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    kind: str, data: bytes, references=None, slice=None, previous=None, *, rules
):
    decoded = inspect_output(kind, data, rules=rules)
    return checked(
        decoded.payload,
        _output_problems(
            _RoleApplication(kind, slice), decoded, references, previous, rules=rules
        ),
    )


def _product_reference_checks(payload):
    if not isinstance(payload, Mapping):
        return ()
    rows = payload.get("slices", ())
    rows = rows if isinstance(rows, (tuple, list)) else ()
    observations = tuple(
        row["observation"]
        for row in rows
        if isinstance(row, Mapping)
        and "observation" in row
        and not _check(TEXT, row["observation"], "")
    )
    return tuple(
        Defect(
            f"DanglingReference: product.slices[{index}].depends_on.{reference}",
            "No output slice has this observation.",
            "Name an observation supplied by another slice in this product output.",
        )
        for index, row in enumerate(rows)
        if isinstance(row, Mapping)
        for reference in (
            row.get("depends_on", ())
            if isinstance(row.get("depends_on", ()), (tuple, list))
            else ()
        )
        if isinstance(reference, str)
        and not _check(STRING, reference, "")
        and reference not in observations
    )


def verification_commands(own, path):
    if not isinstance(own, Mapping):
        return ()
    prefactoring = own.get("prefactoring")
    parts = (
        (own.get("verification"), path + ".verification"),
        (
            prefactoring.get("verification")
            if isinstance(prefactoring, Mapping)
            else None,
            path + ".prefactoring.verification",
        ),
    )
    return tuple(
        (f"{site}[{index}]", command)
        for commands, site in parts
        if isinstance(commands, (tuple, list))
        for index, command in enumerate(commands)
        if not _check(COMMAND, command, f"{site}[{index}]")
    )


def _owed_test_commands(design, identity):
    """The commands of the architectural and contract tests a slice owes.

    A slice owes the tests recorded in its own scope, and the shared ones when it has a code
    target. Pure: reads only its parameters.
    """
    design = _mapping(design)
    own = _mapping(_mapping(design.get("slices")).get(identity))
    scopes = (
        *(
            (_mapping(design.get("shared")),)
            if _code_targets(own.get("targets"))
            else ()
        ),
        _mapping(own.get("records")),
    )
    return tuple(
        command
        for records in scopes
        for name in _COVERAGE_TEST_LISTS
        for record in _sequence(records.get(name))
        for command in (_mapping(record).get("command"),)
        if isinstance(command, str)
    )


def slice_verification(design, identity):
    """The commands a slice's verification runs: those it states, then those of the tests it owes.

    The tool computes the owed commands from the test records, so no record repeats them and a
    verification that omits one cannot be written. A command appears once. Pure.
    """
    own = _mapping(_mapping(_mapping(design).get("slices")).get(identity))
    stated = _sequence(own.get("verification"))
    return tuple(dict.fromkeys((*stated, *_owed_test_commands(design, identity))))


def _owed_commands(payload):
    """Each owed test command of every slice, named by the verification that now runs it."""
    slices = payload.get("slices") if isinstance(payload, Mapping) else None
    return tuple(
        (f"design.slices.{identity}.verification (owed)", command)
        for identity in (slices if isinstance(slices, Mapping) else ())
        for command in _owed_test_commands(payload, identity)
    )


def _design_commands(payload):
    slices = payload.get("slices") if isinstance(payload, Mapping) else None
    return (
        *(
            command
            for identity, own in (slices.items() if isinstance(slices, Mapping) else ())
            for command in verification_commands(own, f"design.slices.{identity}")
        ),
        *_owed_commands(payload),
    )


def confirmed_decision_texts(product, facts):
    """The text of each Confirmed product decision, resolved through the facts it names."""
    return tuple(
        (facts or {}).get(row.get("text"), row.get("text"))
        for row in ((product or _empty_owner.EMPTY).get("decisions") or ())
        if (row.get("status") or _empty_owner.EMPTY).get("kind") == "Confirmed"
    )


def uncarried_confirmed_decisions(stored):
    """Texts of Confirmed product decisions that no shared design constraint carries verbatim.

    A report, not a gate: the design still closes. Both sides are resolved through the stored
    facts, so interned identities compare as their text.
    """
    facts = stored.get("facts") or {}
    carried = {
        facts.get(row.get("text"), row.get("text"))
        for row in (
            ((stored.get("design") or {}).get("shared") or {}).get("constraints") or ()
        )
    }
    return tuple(
        text
        for text in confirmed_decision_texts(stored.get("product"), facts)
        if text not in carried
    )


def _program_problems(commands, programs: ProgramResolution):
    return tuple(
        Defect(
            f"PartInvalid: {path}",
            f"The program of verification command {command!r} does not resolve in the writer's environment.",
            "Install the program on the invoking PATH, or supply an existing root-relative or absolute file; then rerun nwdes slice set or nwdes design close.",
        )
        for path, command in commands
        if not programs.get(command, False)
    )


def apply_output(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    previous: Handoff,
    kind: str,
    data: bytes,
    slice=None,
    *,
    programs: ProgramResolution = _empty_owner.EMPTY,
    rules,
):
    return finish(
        prepare_output(previous, kind, data, slice, programs=programs, rules=rules)
    )


def prepare_output(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    previous: Handoff,
    kind: str,
    data: bytes,
    slice=None,
    *,
    programs: ProgramResolution = _empty_owner.EMPTY,
    rules,
):
    return _prepare_decoded(
        previous,
        _RoleApplication(kind, slice),
        inspect_output(kind, data, rules=rules),
        programs=programs,
        rules=rules,
    )


def _prepare_decoded(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    previous,
    application: _RoleApplication,
    decoded,
    *,
    programs: ProgramResolution = _empty_owner.EMPTY,
    resolution=_empty_owner.EMPTY,
    rules,
):
    kind, slice = application.kind, application.slice
    payload = decoded.payload
    references = _prior_references(previous)
    problems = (
        *_output_problems(
            application, decoded, references, previous, resolution, rules=rules
        ),
        *(
            _expectation_set_problems(previous, application.action)
            if kind == "expectations"
            else ()
        ),
        *(
            _expectation_row_problems(previous, decoded.payload)
            if kind == "expectations" and decoded.outcome == "accepted"
            else ()
        ),
        *(
            waiver_problems(decoded.payload)
            if kind == "expectations" and decoded.outcome == "accepted"
            else ()
        ),
        *(
            _program_problems(_design_commands(payload), programs)
            if kind == "design" and decoded.outcome == "accepted"
            else ()
        ),
    )
    if problems:
        return checked(None, problems)
    return Built(
        PreparedHandoff(lambda: _apply_part(previous, kind, payload, slice), decoded)
    )


def _fixed_waivers(previous):
    """The waivers of the fixed set, each text field as its author stated it, for the examination snapshot."""
    resolve = _fact_text(previous.facts)
    waivers = (previous.expectations or _empty_owner.EMPTY).get(
        "waivers", _empty_owner.EMPTY
    )
    return _record_owner.Record(
        (
            identity,
            _record_owner.Record(
                (name, resolve(value)) for name, value in waiver.items()
            ),
        )
        for identity, waiver in waivers.items()
    )


def _candidate_part(previous, kind, payload, slice):
    spec = CANONICAL_SCHEMAS["examination"] if kind == "examine" else ROLE_SCHEMAS[kind]
    outside = _published_outside(payload) if kind == "examine" else None
    payload = (
        snapshot_waivers(examination_verdicts(payload), _fixed_waivers(previous))
        if kind == "examine"
        else payload
    )
    built, facts, counters = _build(
        spec,
        {name: child for name, child in payload.items() if name != "adrs"}
        if kind == "design"
        else payload,
        getattr(previous, kind, None),
        previous.facts,
        previous.counters,
    )
    outside_built = None
    if outside is not None:
        outside_built, facts, counters = _build(
            CANONICAL_SCHEMAS["outside"], outside, previous.outside, facts, counters
        )
    if kind == "product":
        observations = {
            facts[row["observation"]]: row["id"] for row in built.get("slices", ())
        }
        rows = tuple(
            _freeze_owner.freeze(
                {
                    **row,
                    **(
                        {
                            "depends_on": tuple(
                                observations.get(reference, reference)
                                for reference in row["depends_on"]
                            )
                        }
                        if "depends_on" in row
                        else {}
                    ),
                }
            )
            for row in built["slices"]
        )
        built = _freeze_owner.freeze({**built, "slices": rows})
        updated = replace(previous, product=built)
    elif kind == "acceptance":
        updated = replace(
            previous,
            acceptance=_freeze_owner.freeze({**previous.acceptance, slice: built}),
        )
    elif kind == "charter":
        updated = replace(
            previous,
            charter=_record_owner.Record((("kind", "Feature"), *built.items())),
        )
    elif kind == "expectations":
        updated = replace(previous, expectations=built)
    elif kind == "examine":
        updated = replace(previous, examination=built, outside=outside_built)
    elif kind == "design":
        acceptance, facts, counters = _acceptance_for_design(
            previous.acceptance, built, previous.product, facts, counters
        )
        updated = replace(previous, design=built, acceptance=acceptance)
    else:
        updated = replace(previous, **{kind: built})
    return replace(updated, facts=facts, counters=counters)


def _apply_part(previous, kind, payload, slice):
    candidate = _candidate_part(previous, kind, payload, slice)
    operation = (
        "expectations revise"
        if kind == "expectations" and previous.expectations
        else kind + " apply"
    )
    candidate, notices = _withdraw_references(previous, candidate, operation)
    return validate(_prune(replace(candidate, withdrawals=notices)))


def _row_citations(row):
    """The design records an acceptance row cites: its covers and the record each obligation key belongs to.

    An obligation key names its record by the prefix before its slash (L12/F34 belongs to L12), so a
    row bound through obligations is withdrawn with the law or test it binds. Pure.
    """
    keys = _sequence(_mapping(row.get("disposition")).get("obligations"))
    return (
        *_sequence(row.get("covers")),
        *(key.partition("/")[0] for key in keys if isinstance(key, str)),
    )


def _retired_causes(references, retired):
    return tuple(sorted(set(references) & retired, key=id_order))


def _withdraw_references(previous, candidate, operation):
    """Construct the dependency closure and its notices without publishing effects."""
    if operation not in (
        "product apply",
        "design apply",
        "slice set",
        "expectations revise",
        "expectations apply",
    ):
        return candidate, ()
    retired_slices = frozenset(previous._references.slices or ()) - frozenset(
        candidate._references.slices or ()
    )
    architect = "Re-run nw-solution-architect against the current handoff; record corrected values with design verbs and nwdes design close."

    def acceptance_how(key):
        return f"Re-run nw-acceptance-designer for {key} against the current handoff; record coverage with acceptance row add and nwdes acceptance close --slice {key}."

    def notice(path, causes, how, why=None):
        return f"WITHDRAWN WHAT: {path} | WHY: {why or operation + ' retired ' + ', '.join(causes) + '.'} | HOW: {how}"

    design = candidate.design
    if design is not None:
        slices = design.get("slices", _empty_owner.EMPTY)
        kept = _record_owner.Record(
            (key, own) for key, own in slices.items() if key not in retired_slices
        )
        design = _freeze_owner.freeze(
            {
                **design,
                "slices": kept,
                "shared": {
                    name: tuple(
                        {
                            **row,
                            "slices": tuple(
                                slice
                                for slice in row.get("slices", ())
                                if slice not in retired_slices
                            ),
                        }
                        for row in rows
                    )
                    if name in ("decisions", "constraints")
                    else rows
                    for name, rows in (
                        design.get("shared") or _empty_owner.EMPTY
                    ).items()
                },
            }
        )
    parent_notices = _record_owner.Record(
        (
            key,
            notice(
                f"design.slices.{key}",
                (key,),
                "Re-run nw-solution-architect for any replacement slice chosen by the root; record corrected values with design verbs and nwdes design close.",
            ),
        )
        for key in (previous.design or _empty_owner.EMPTY).get(
            "slices", _empty_owner.EMPTY
        )
        if key in retired_slices
    )
    candidate = replace(candidate, design=design)
    retired = previous._references.known - candidate._references.known
    oracles = _record_owner.Record(
        (key, causes)
        for key, own in (design or _empty_owner.EMPTY)
        .get("slices", _empty_owner.EMPTY)
        .items()
        for causes in (
            _retired_causes(
                (own.get("public_oracle") or _empty_owner.EMPTY).get("promises", ()),
                retired,
            ),
        )
        if causes
    )
    if design is not None:
        candidate = replace(
            candidate,
            design=_freeze_owner.freeze(
                {
                    **design,
                    "slices": _record_owner.Record(
                        (
                            key,
                            _record_owner.Record(
                                (name, child)
                                for name, child in own.items()
                                if key not in oracles or name != "public_oracle"
                            ),
                        )
                        for key, own in design.get("slices", _empty_owner.EMPTY).items()
                    ),
                }
            ),
        )
    design_notices = tuple(
        parent_notices[key]
        if key in parent_notices
        else notice(f"design.slices.{key}.public_oracle", oracles[key], architect)
        for key in dict.fromkeys(
            (
                *(previous.design or _empty_owner.EMPTY).get(
                    "slices", _empty_owner.EMPTY
                ),
                *(design or _empty_owner.EMPTY).get("slices", _empty_owner.EMPTY),
            )
        )
        if key in parent_notices or key in oracles
    )
    acceptance = _record_owner.Record(
        (key, rows)
        for key, rows in candidate.acceptance.items()
        if key not in retired_slices
    )
    acceptance_notices = tuple(
        item
        for key, rows in previous.acceptance.items()
        for item in (
            (
                notice(
                    f"acceptance.{key}",
                    (key,),
                    "Re-run nw-acceptance-designer for any replacement slice chosen by the root; record coverage with acceptance row add and nwdes acceptance close --slice S.",
                ),
            )
            if key in retired_slices
            else tuple(
                notice(f"acceptance.{key}[{index}]", causes, acceptance_how(key))
                for index, row in enumerate(rows)
                for causes in (_retired_causes(_row_citations(row), retired),)
                if causes
            )
        )
    )
    acceptance = _record_owner.Record(
        (
            key,
            tuple(
                row for row in rows if not _retired_causes(_row_citations(row), retired)
            ),
        )
        for key, rows in acceptance.items()
    )
    withdrawn_expectations = _record_owner.Record(
        (row["id"], (f"expectations.rows[{index}] ({row['id']})", causes))
        for index, row in enumerate(
            (previous.expectations or _empty_owner.EMPTY).get("rows", ())
        )
        for causes in (_retired_causes(row.get("promises", ()), retired),)
        if causes
    )
    expectation_notices = tuple(
        notice(
            path,
            causes,
            "Re-run nw-user-examiner --task expectations against the current product; record the revised rows with nwdes expectations close --revise.",
        )
        for path, causes in withdrawn_expectations.values()
    )
    expectations = candidate.expectations
    if expectations is not None:
        expectations = _freeze_owner.freeze(
            {
                **expectations,
                "rows": tuple(
                    row
                    for row in expectations.get("rows", ())
                    if row["id"] not in withdrawn_expectations
                ),
                **(
                    {
                        "waivers": _record_owner.Record(
                            (identity, waiver)
                            for identity, waiver in expectations["waivers"].items()
                            if identity not in withdrawn_expectations
                        )
                    }
                    if "waivers" in expectations
                    else {}
                ),
            }
        )
    kept_expectations = frozenset(
        row["id"] for row in (expectations or _empty_owner.EMPTY).get("rows", ())
    )
    examination_notices = tuple(
        notice(
            f"examination.{key}",
            (key,),
            "Re-run nw-user-examiner --task examine "
            + (
                "after revising expectations"
                if key in withdrawn_expectations
                else "against the current expectations"
            )
            + "; "
            + EXAMINATION_RECORD_HOW,
            withdrawn_expectations[key][0] + " was withdrawn."
            if key in withdrawn_expectations
            else None,
        )
        for key in previous.examination
        if key not in kept_expectations
    )
    examination = _record_owner.Record(
        (key, verdict)
        for key, verdict in candidate.examination.items()
        if key in kept_expectations
    )
    return replace(
        candidate,
        acceptance=acceptance,
        expectations=expectations,
        examination=examination,
    ), (
        *design_notices,
        *acceptance_notices,
        *expectation_notices,
        *examination_notices,
    )


def parse(data: bytes):
    return inspect_handoff(data).result


def lift_version_2(raw: _record_owner.Record) -> _record_owner.Record:
    """Lift legacy shared fact references without changing their authored text."""
    design = raw.get("design")
    if not isinstance(design, Mapping):
        return _freeze_owner.freeze({**raw, "version": 3})
    shared = design.get("shared")
    if not isinstance(shared, Mapping):
        return _freeze_owner.freeze({**raw, "version": 3})
    counters = raw.get("counters")
    if not isinstance(counters, Mapping):
        return _freeze_owner.freeze({**raw, "version": 3})

    def lift(state, pair):
        entries, issued = state
        name, kind = pair
        rows = shared.get(name)
        if not isinstance(rows, tuple) or not all(isinstance(row, str) for row in rows):
            return state

        start = issued.get(kind, 0)
        if type(start) is not int or start < 0:
            return state
        lifted = tuple(
            _record_owner.Record(
                (("id", f"{kind}{number}"), ("text", text), ("slices", ()))
            )
            for number, text in enumerate(rows, start + 1)
        )
        return {**entries, name: lifted}, _record_owner.Record(
            (*issued.items(), (kind, start + len(rows)))
        )

    shared, counters = reduce(
        lift, (("decisions", "D"), ("constraints", "K")), (shared, counters)
    )
    return _freeze_owner.freeze(
        {
            **raw,
            "version": 3,
            "counters": counters,
            "design": {**design, "shared": shared},
        }
    )


def _legacy_charter_shape_problems(raw):
    legacy = raw.get("charters")
    if _absent(legacy):
        return ()
    facts = raw.get("facts")
    return _check(
        LEGACY_CHARTERS,
        legacy,
        "charters",
        canonical=True,
        facts=facts if isinstance(facts, Mapping) else None,
    )


def lift_version_3(raw: _record_owner.Record) -> _record_owner.Record:
    """Preserve legacy charter text and labels in the feature-level choice."""
    legacy = raw.get("charters", _empty_owner.EMPTY)
    current = {name: child for name, child in raw.items() if name != "charters"}
    if legacy != _empty_owner.EMPTY and not _absent(legacy):
        current["charter"] = (
            _record_owner.Record(
                (("kind", "Feature"), *next(iter(legacy.values())).items())
            )
            if len(legacy) == 1
            else _record_owner.Record((("kind", "LegacySlices"), ("slices", legacy)))
        )
    return _freeze_owner.freeze({**current, "version": 4})


def lift_stored_citations(raw):
    """Read the Tested rows stored in the nwdes 4.5.0 form as their two fields.

    4.5.0 kept a row's citation as one string, `path::name`, and read it by a cut at its first `::`: the
    text before is the file, and the rest, separators included, is the name. The same cut is made here in
    memory, so the published bytes stay as they are and the verbs write the row in the current form. A
    stored text with no separator cites the whole file: it is the test_path and the row holds no test. A
    row that already holds test_path is left as it is.
    """
    if not isinstance(raw, Mapping) or raw.get("version") != 4:
        return raw
    acceptance = raw.get("acceptance")
    if not isinstance(acceptance, Mapping):
        return raw
    return _freeze_owner.freeze(
        {
            **raw,
            "acceptance": {
                identity: tuple(map(_lift_citation, rows))
                if isinstance(rows, (tuple, list))
                else rows
                for identity, rows in acceptance.items()
            },
        }
    )


def _lift_citation(row):
    disposition = row.get("disposition") if isinstance(row, Mapping) else None
    if not (
        isinstance(disposition, Mapping)
        and disposition.get("kind") == "Tested"
        and "test_path" not in disposition
        and isinstance(disposition.get("test"), str)
    ):
        return row
    test_path, separator, test = disposition["test"].partition("::")
    lifted = {**disposition, "test_path": test_path, "test": test}
    if not separator:
        del lifted["test"]
    return _freeze_owner.freeze({**row, "disposition": lifted})


def inspect_handoff(data: bytes):
    parsed = parse_json(data, "handoff", "HandoffInvalid")
    if isinstance(parsed, Refused):
        return HandoffInput(parsed, None)
    raw = parsed.value
    legacy_problems = ()
    if isinstance(raw, _record_owner.Record) and raw.get("version") == 2:
        raw = lift_version_2(raw)
    if isinstance(raw, _record_owner.Record) and raw.get("version") == 3:
        legacy_problems = _legacy_charter_shape_problems(raw)
        raw = (
            _freeze_owner.freeze(
                {
                    **{
                        name: child
                        for name, child in raw.items()
                        if name not in ("charters", "charter")
                    },
                    "version": 4,
                }
            )
            if legacy_problems
            else lift_version_3(raw)
        )
    # Strict JSON spells every null/empty-list value with one of these tokens.
    # Quoted matches conservatively use the schema normalizer as well.
    normalized = (
        normalize_input(HANDOFF_INPUT, raw)
        if b"null" in data or _EMPTY_JSON_ARRAY.search(data)
        else NormalizedInput(raw)
    )
    raw = normalized.value
    raw = lift_stored_citations(raw)
    if (
        not isinstance(raw, _record_owner.Record)
        or raw.get("schema") != "nwdes.handoff"
        or raw.get("version") != 4
    ):
        return HandoffInput(
            checked(
                None,
                (
                    Defect(
                        "HandoffInvalid: handoff",
                        "Expected an object.",
                        "Supply a canonical handoff.",
                    ),
                ),
            ),
            None,
        )
    allowed = HANDOFF_INPUT.allowed
    unknown = tuple(
        _invalid("handoff." + name, "Unknown field.")
        for name in raw
        if name not in allowed
    )
    missing = tuple(
        _missing_work()
        if name == "work"
        else _invalid("handoff." + name, "Required field is missing.", True)
        for name in ("request", "scope", "work", "facts", "counters")
        if name not in raw or _absent(raw[name])
    )
    scope_raw = raw.get("scope")
    scope = (
        build_scope(scope_raw.get("kind"), scope_raw.get("id"))
        if isinstance(scope_raw, _record_owner.Record)
        else Built(None)
        if "scope" not in raw
        else checked(None, (_invalid("handoff.scope", "Expected a scope object."),))
    )
    scope_keys = tuple(
        _invalid("handoff.scope." + name, "Unknown field.")
        for name in (scope_raw if isinstance(scope_raw, _record_owner.Record) else ())
        if name
        not in (("kind",) if scope_raw.get("kind") == "Project" else ("kind", "id"))
    )
    tables = tuple(
        _invalid(name, "Expected an object.")
        for name in ("facts", "counters")
        if name in raw and not isinstance(raw[name], _record_owner.Record)
    )
    fact_values = (
        raw.get("facts")
        if isinstance(raw.get("facts"), _record_owner.Record)
        else _empty_owner.EMPTY
    )
    counters = (
        raw.get("counters")
        if isinstance(raw.get("counters"), _record_owner.Record)
        else _empty_owner.EMPTY
    )
    metadata = (
        *(
            defect
            for identity, text in fact_values.items()
            for defect in _check(TEXT, text, "facts." + identity)
        ),
        *(
            _invalid("facts." + identity, "Expected a fact id assigned by nwdes.")
            for identity in fact_values
            if not _FACT_ID.fullmatch(identity)
        ),
        *(
            _invalid(
                "counters." + kind,
                "Expected the non-negative last-issued integer for a declared id kind.",
            )
            for kind, number in counters.items()
            if kind not in "FPSBLNCYTEDK"
            or len(kind) != 1
            or type(number) is not int
            or number < 0
        ),
    )
    facts = _freeze_owner.freeze(fact_values)
    locations = tuple(
        location
        for name, spec in CANONICAL_PARTS
        if name in raw
        for location in _record_locations(spec, raw[name], name)
    )
    identities = tuple(identity for identity, _, _ in locations)
    issued = (
        *tuple(identity for identity in facts if _FACT_ID.fullmatch(identity)),
        *identities,
    )
    product = raw.get("product")
    slice_rows = product.get("slices", ()) if isinstance(product, Mapping) else ()
    slices = tuple(
        row["id"]
        for row in (slice_rows if isinstance(slice_rows, tuple) else ())
        if isinstance(row, Mapping)
        and isinstance(row.get("id"), str)
        and not _id_defects("S", row["id"], "")
    )
    first_record_sites = dict(
        reversed(tuple((identity, site) for identity, _, site in locations))
    )
    first_fact_ids = dict(
        reversed(
            tuple(
                (text, identity)
                for identity, text in facts.items()
                if isinstance(text, str)
            )
        )
    )
    part_problems = (
        *tuple(
            defect
            for name, spec in CHECKED_PARTS
            if name in raw and not _absent(raw[name])
            for defect in _check(
                spec,
                raw[name],
                name,
                True,
                facts._index
                if isinstance(raw.get("facts"), _record_owner.Record)
                else None,
            )
        ),
        *_stored_requirements(raw, facts),
    )
    record_problems = tuple(
        Defect(
            f"InconsistentFacts: {site}.id",
            f"Record id {identity} also identifies {first_record_sites[identity]}.",
            "Use the canonical handoff emitted by nwdes; each record id identifies one record.",
        )
        for identity, _, site in locations
        if first_record_sites[identity] != site
    )
    namespace_problems = tuple(
        problem
        for problem in part_problems
        if isinstance(problem, _ValueProblem) and problem.id_kinds
    )
    damaged_records = frozenset(
        identity
        for identity, _, site in locations
        if any(
            isinstance(problem, _ValueProblem)
            and (
                problem.path == site
                or problem.path.startswith((site + ".", site + "["))
            )
            for problem in part_problems
        )
    )
    targets = _ReferenceTargets(
        frozenset(
            identity
            for identity, _, site in locations
            if site.startswith(("product.", "design.", "expectations."))
        ),
        slices,
        tuple(
            dict.fromkeys(
                (
                    *(
                        kind
                        for problem in namespace_problems
                        for kind in problem.id_kinds
                    ),
                    *(
                        identity[0]
                        for identity, _, _ in locations
                        if identity in damaged_records
                    ),
                )
            )
        ),
        frozenset(
            (
                *damaged_records,
                *(
                    identity
                    for identity, _, site in locations
                    if first_record_sites[identity] != site
                ),
            )
        ),
        (*record_problems, *namespace_problems),
    )
    defects = (
        *unknown,
        *missing,
        *tables,
        *scope_keys,
        *(scope.defects if isinstance(scope, Refused) else ()),
        *metadata,
        *record_problems,
        *(
            Defect(
                f"InconsistentFacts: facts.{identity}",
                f"The same text is already interned as {first_fact_ids[text]}.",
                "Use the canonical handoff emitted by nwdes with one fact id per text.",
            )
            for identity, text in facts.items()
            if isinstance(text, str) and first_fact_ids[text] != identity
        ),
        *(
            _invalid(
                "counters." + kind,
                "Last-issued counter is behind an existing identity.",
            )
            for kind in dict.fromkeys(identity[0] for identity in issued)
            if isinstance(raw.get("counters"), _record_owner.Record)
            and type(counters.get(kind, 0)) is int
            and counters.get(kind, 0) >= 0
            and counters.get(kind, 0)
            < max(int(identity[1:]) for identity in issued if identity[0] == kind)
        ),
        *_table_reference_defects(normalized.absent_references, targets),
        *(
            defect
            for name, spec in CANONICAL_PARTS
            if name in raw
            for defect in _references(spec, raw[name], targets, name)
        ),
        *part_problems,
        *legacy_problems,
    )
    if defects:
        fields = _record_owner.Record(
            (
                *(
                    (problem.path, problem)
                    for problem in (
                        *tables,
                        *metadata,
                        *part_problems,
                        *legacy_problems,
                    )
                    if isinstance(problem, _ValueProblem)
                ),
                *((("charter", legacy_problems[0]),) if legacy_problems else ()),
            )
        )
        return HandoffInput(checked(None, defects), targets, raw, fields)
    value = Handoff(
        raw["request"],
        scope.value,
        _freeze_owner.freeze(raw["work"]),
        _freeze_owner.freeze(raw["counters"]),
        facts,
        **{
            name: _freeze_owner.freeze(raw[name])
            for name in (
                "product",
                "design",
                "acceptance",
                "expectations",
                "charter",
                "examination",
                "outside",
            )
            if name in raw and not _absent(raw[name])
        },
    )
    return HandoffInput(Built(value), targets, raw)


def _comparison_value(value):
    if (
        isinstance(value, tuple)
        and value
        and all(isinstance(child, Mapping) and "id" in child for child in value)
    ):
        return {child["id"]: child for child in value}
    return value


def compare(previous: Handoff, new: Handoff):
    """Compare schema observations; only TEXT fields denote interned facts."""

    def changes(old, current, path):
        if old == current:
            return ()
        old, current = _comparison_value(old), _comparison_value(current)
        if isinstance(old, Mapping) and isinstance(current, Mapping):
            old_keys = {
                key
                for key, child in old.items()
                if child not in (None, (), _empty_owner.EMPTY)
            }
            new_keys = {
                key
                for key, child in current.items()
                if child not in (None, (), _empty_owner.EMPTY)
            }
            return tuple(
                pair
                for key in sorted(old_keys | new_keys)
                for pair in (
                    (("ADDED", (path + "." + key).lstrip(".")),)
                    if key not in old_keys
                    else (("REMOVED", (path + "." + key).lstrip(".")),)
                    if key not in new_keys
                    else changes(old[key], current[key], (path + "." + key).lstrip("."))
                )
            )
        if (
            isinstance(old, tuple)
            and isinstance(current, tuple)
            and len(old) == len(current)
        ):
            return tuple(
                pair
                for index, (before, after) in enumerate(zip(old, current, strict=True))
                for pair in changes(before, after, f"{path}[{index}]")
            )
        return () if old == current else (("REPLACED", path),)

    def view(handoff):
        return {
            name: expanded(spec, getattr(handoff, name), handoff.facts)
            for name, spec in CANONICAL_PARTS
        } | {
            "scope": handoff.scope,
        }

    return changes(view(previous), view(new), "")


def project_design(design, slice):
    """Keep a slice and only the shared decisions and constraints that govern it."""
    if design is None or isinstance(design, UnavailableInput):
        return design
    shared = design.get("shared") or _empty_owner.EMPTY
    parts = design.get("slices") or _empty_owner.EMPTY
    if isinstance(shared, UnavailableInput) or isinstance(parts, UnavailableInput):
        return design
    return _record_owner.Record(
        (
            *((("paradigm", design["paradigm"]),) if "paradigm" in design else ()),
            (
                "shared",
                _record_owner.Record(
                    (
                        name,
                        tuple(
                            _freeze_owner.freeze({**row, "slices": (slice,)})
                            for row in sorted(
                                shared.get(name, ()), key=lambda row: int(row["id"][1:])
                            )
                            if slice in row.get("slices", ())
                        ),
                    )
                    for name in ("decisions", "constraints")
                ),
            ),
            (
                "slices",
                _record_owner.Record(((slice, parts[slice]),))
                if slice in parts
                else _empty_owner.EMPTY,
            ),
        )
    )


def affected_slices(previous: Handoff, new: Handoff) -> tuple[str, ...]:
    """Compute changes in slice-owned designs and cited shared record meaning."""
    old_design, new_design = (
        previous.design or _empty_owner.EMPTY,
        new.design or _empty_owner.EMPTY,
    )
    old_own, new_own = (
        old_design.get("slices", _empty_owner.EMPTY),
        new_design.get("slices", _empty_owner.EMPTY),
    )
    own_ids = old_own.keys() | new_own.keys()
    affected = {
        identity
        for identity in own_ids
        if expanded(SLICE_DESIGN, old_own.get(identity), previous.facts)
        != expanded(SLICE_DESIGN, new_own.get(identity), new.facts)
    }

    def changed_members(before, after):
        old_members = frozenset(before.get("slices", ()))
        new_members = frozenset(after.get("slices", ()))
        changed_text = previous.facts.get(before.get("text")) != new.facts.get(
            after.get("text")
        )
        return old_members | new_members if changed_text else old_members ^ new_members

    def shared_changes(name):
        old_records = {
            row["id"]: row
            for row in old_design.get("shared", _empty_owner.EMPTY).get(name, ())
        }
        new_records = {
            row["id"]: row
            for row in new_design.get("shared", _empty_owner.EMPTY).get(name, ())
        }
        return frozenset(
            slice
            for identity in old_records.keys() | new_records.keys()
            for slice in changed_members(
                old_records.get(identity, _empty_owner.EMPTY),
                new_records.get(identity, _empty_owner.EMPTY),
            )
        )

    return tuple(
        sorted(
            affected | shared_changes("decisions") | shared_changes("constraints"),
            key=lambda identity: int(identity[1:]),
        )
    )


def set_work(previous, values, slice=None, rework=False):
    return finish(prepare_work(previous, values, slice, rework))


def prepare_work(previous, values, slice=None, rework=False):
    supplied = (
        _check(REWORK, values, "work.rework")
        if rework and values is not None
        else ()
        if rework
        else _check(WORK_PATCH, values, "work")
    )
    references = _prior_references(previous)
    target = _slice_problems(slice, references)
    if target:
        return checked(None, (*supplied, *target))
    if slice is not None and (
        references is None
        or references.slices is None
        or not _reference_available(slice, references)
    ):
        return checked(
            None,
            (
                *supplied,
                *_unit_defects(previous.product),
                *(references.defects if references is not None else ()),
            ),
        )
    current = (
        next(
            row.get("work", _empty_owner.EMPTY)
            for row in previous.product["slices"]
            if isinstance(row, Mapping) and row.get("id") == slice
        )
        if slice
        else previous.work
    )
    if isinstance(current, UnavailableInput):
        return checked(None, (*supplied, current.defect))
    absent = (
        (_missing_work(slice),) if rework and values is not None and not current else ()
    )
    if supplied or absent:
        return checked(None, (*supplied, *absent))
    if rework and values is None and not current:
        return Built(PreparedHandoff(lambda: Built(previous)))
    payload = expanded(WORK, current, previous.facts)
    raw = (
        (
            {**payload, "rework": values}
            if values is not None
            else {name: child for name, child in payload.items() if name != "rework"}
        )
        if rework
        else {**payload, **values}
    )
    defects = _check(WORK, raw, "work")
    if defects:
        return checked(None, defects)
    return Built(PreparedHandoff(lambda: _apply_work(previous, current, raw, slice)))


def _apply_work(previous, current, raw, slice):
    built, facts, counters = _build(
        WORK, raw, current, previous.facts, previous.counters
    )
    if slice:
        product = _freeze_owner.freeze(
            {
                **previous.product,
                "slices": tuple(
                    _freeze_owner.freeze({**row, "work": built})
                    if row["id"] == slice
                    else row
                    for row in previous.product["slices"]
                ),
            }
        )
        result = replace(previous, product=product, facts=facts, counters=counters)
    else:
        result = replace(previous, work=built, facts=facts, counters=counters)
    return Built(_prune(result))


@dataclass(frozen=True)
class _SlicePromises:
    """The pending slice's positional own list and effective non-own citations."""

    owned: tuple[str, ...]
    supplied: tuple[str, ...]
    cited: tuple[str, ...]

    @property
    def retained(self):
        return self.owned[: len(self.supplied)] if self.supplied else self.owned

    @property
    def removed(self):
        return (
            frozenset(self.owned[len(self.supplied) :])
            if self.supplied
            else frozenset()
        )

    def payload(self, rows):
        if not self.supplied:
            return rows
        replacements = _record_owner.Record(
            zip(self.owned, self.supplied, strict=False)
        )
        removed = self.removed
        return (
            *(
                {"kind": "Outcome", "id": row["id"], "text": replacements[row["id"]]}
                if row["id"] in replacements
                else row
                for row in rows
                if row["id"] not in removed
            ),
            *(
                {"kind": "Outcome", "text": text}
                for text in self.supplied[len(self.owned) :]
            ),
        )

    def references(self, rows):
        return (
            *self.retained,
            *(
                next(
                    row["id"]
                    for row in rows
                    if row["kind"] == "Outcome" and row["text"] == text
                )
                for text in self.supplied[len(self.owned) :]
            ),
            *self.cited,
        )


def _slice_promises(previous, values):
    scalar = parse_slice_id(values.slice)
    flags = (
        *_check(_spec_builders_owner.array(TEXT), values.promises, "--promise"),
        *_check(_spec_builders_owner.array(PROMISE_REFERENCE), values.cites, "--cites"),
        *(scalar.defects if isinstance(scalar, Refused) else ()),
    )
    if flags:
        return checked(None, flags)
    if values.slice is None:
        return Built(_SlicePromises((), values.promises, values.cites))
    product = previous.product
    design = previous.design
    if isinstance(product, UnavailableInput):
        return product
    if isinstance(design, UnavailableInput):
        return design
    promises = (product or _empty_owner.EMPTY).get("promises", ())
    slices = (design or _empty_owner.EMPTY).get("slices") or _empty_owner.EMPTY
    missing = _unavailable((promises, slices))
    if missing is not None:
        return missing
    selected = slices.get(values.slice) or _empty_owner.EMPTY
    oracle = selected.get("public_oracle") or _empty_owner.EMPTY
    shared = frozenset(
        identity
        for key, own in slices.items()
        if key != values.slice
        for identity in (own.get("public_oracle") or _empty_owner.EMPTY).get(
            "promises", ()
        )
    )
    known = frozenset(row["id"] for row in promises)
    owned = tuple(
        identity
        for identity in oracle.get("promises", ())
        if identity in known and identity not in shared and identity not in values.cites
    )
    own_ids = frozenset(owned)
    cited = values.cites or tuple(
        identity for identity in oracle.get("promises", ()) if identity not in own_ids
    )
    return Built(_SlicePromises(owned, values.promises, cited))


@dataclass(frozen=True)
class SliceValues:
    observation: str | None
    design: _record_owner.Record
    paradigm: str | None = None
    slice: str | None = None
    promises: tuple[str, ...] = ()
    cites: tuple[str, ...] = ()
    decisions: tuple[str, ...] | None = None
    constraints: tuple[str, ...] | None = None

    @property
    def intent(self):
        return _freeze_owner.freeze(
            {
                "observation": self.observation,
                **({"id": self.slice} if self.slice else {}),
            }
        )


def set_slice(
    previous: Handoff,
    values: SliceValues,
    *,
    programs: ProgramResolution = _empty_owner.EMPTY,
    rules,
):
    return finish(prepare_slice(previous, values, programs=programs, rules=rules))


def _missing_slice_flags(values):
    fields = {"observation": values.observation}
    if isinstance(values.design, Mapping) and not is_prose_only(values.design):
        fields.update(
            oracle=values.design.get("oracle"),
            command=values.design.get("verification"),
        )
        public = values.design.get("public_oracle", _empty_owner.EMPTY)
        if public is None:
            public = _empty_owner.EMPTY
        if isinstance(public, Mapping):
            fields.update((name, public.get(name)) for name in PUBLIC_ORACLE.required)
    return tuple(
        missing_flag(name)
        for name in _REQUIRED_FLAGS["slice"]
        if name in fields and _absent(fields[name])
    )


def _resolve_slice_values(previous, values, supplied):
    """Resolve creation or retention only from the selected produced design unit."""
    scalar = parse_slice_id(values.slice)
    if isinstance(scalar, Refused):
        return scalar
    current = None
    if scalar.value is not None:
        design = previous.design
        if isinstance(design, UnavailableInput):
            return design
        slices = (design or _empty_owner.EMPTY).get("slices", _empty_owner.EMPTY)
        if isinstance(slices, UnavailableInput):
            return slices
        current = slices.get(scalar.value)
        missing = _unavailable(current if current is not None else slices)
        if missing is not None:
            return missing
    if current is None:
        return checked(values, (*supplied, *_missing_slice_flags(values)))
    if supplied:
        return checked(None, supplied)
    retained = expanded(SLICE_DESIGN, current, previous.facts)
    missing = _unavailable(retained)
    if missing is not None:
        return missing
    observation = values.observation
    if observation is None:
        product = previous.product
        if isinstance(product, UnavailableInput):
            return product
        slices = (product or _empty_owner.EMPTY).get("slices", ())
        if isinstance(slices, UnavailableInput):
            return slices
        target = next(
            (
                row
                for row in slices
                if isinstance(row, Mapping) and row.get("id") == scalar.value
            ),
            None,
        )
        missing = _unavailable(target if target is not None else slices)
        if missing is not None:
            return missing
        if target is None:
            return UnavailableInput(
                next(
                    iter(
                        _slice_problems(scalar.value, _prior_references(previous))
                        or _prior_references(previous).defects
                    )
                )
            )
        observation = expanded(TEXT, target["observation"], previous.facts)
        if isinstance(observation, UnavailableInput):
            return observation
    design = {**retained, **values.design}
    public = values.design.get("public_oracle")
    if public:
        design["public_oracle"] = {**retained.get("public_oracle", {}), **public}
    elif "public_oracle" in retained:
        design["public_oracle"] = retained["public_oracle"]
    else:
        design.pop("public_oracle", None)
    targets = values.design.get("targets")
    if targets:
        changed = frozenset(row["change"] for row in targets)
        design["targets"] = tuple(
            row
            for change in TARGET.index["change"].members
            for row in (targets if change in changed else retained.get("targets", ()))
            if row["change"] == change
        )
    return Built(
        replace(values, observation=observation, design=_freeze_owner.freeze(design))
    )


def _slice_observation_problems(previous, slice, observation):
    scalar = parse_slice_id(slice)
    if (
        not isinstance(scalar, Built)
        or scalar.value is None
        or not isinstance(observation, Built)
        or observation.value is None
    ):
        return ()
    product = previous.product
    if product is None or isinstance(product, UnavailableInput):
        return ()
    slices = product.get("slices", ())
    if isinstance(slices, UnavailableInput):
        return ()
    if not any(
        isinstance(row, Mapping) and row.get("id") == scalar.value for row in slices
    ):
        return ()
    return tuple(
        Defect(
            "InconsistentFacts: --observation",
            f"An observation identifies one slice and equals {row['id']}'s observation.",
            f"Give {scalar.value} a distinct observation or update {row['id']} "
            f"with --slice {row['id']}.",
        )
        for row in slices
        if isinstance(row, Mapping)
        and isinstance(row.get("id"), str)
        and row["id"] != scalar.value
        and _unavailable(row) is None
        and expanded(TEXT, row["observation"], previous.facts) == observation.value
    )


def _slice_citation_problems(previous, values):
    if values.decisions is None and values.constraints is None:
        return ()
    design = previous.design
    if isinstance(design, UnavailableInput):
        return (design.defect,)
    shared = (design or _empty_owner.EMPTY).get("shared") or _empty_owner.EMPTY
    if isinstance(shared, UnavailableInput):
        return (shared.defect,)

    def inspect(name, flag, cited, kind):
        if cited is None:
            return ()
        problems = (
            *_unit_defects(cited),
            *_check(
                _spec_builders_owner.array(_spec_owner.Spec("reference", (kind,))),
                cited,
                "--" + flag,
            ),
        )
        rows = shared.get(name, ())
        unavailable = _unit_defects(rows)
        if problems or unavailable:
            return (*problems, *unavailable)
        known = frozenset(row["id"] for row in rows)
        return tuple(
            Defect(
                f"DanglingReference: --{flag} {identity}",
                f"No shared {flag} has identity {identity}.",
                f"Use an existing shared {flag} id from the architecture brief.",
            )
            for identity in cited
            if identity not in known
        )

    return (
        *inspect("decisions", "decision", values.decisions, "D"),
        *inspect("constraints", "constraint", values.constraints, "K"),
    )


def _slice_membership(shared, identity, values):
    updates = {"decisions": values.decisions, "constraints": values.constraints}
    return _record_owner.Record(
        (
            name,
            tuple(
                _freeze_owner.freeze(
                    {
                        **row,
                        "slices": tuple(
                            sorted(
                                (set(row.get("slices", ())) - {identity})
                                | ({identity} if row["id"] in updates[name] else set()),
                                key=lambda slice: int(slice[1:]),
                            )
                        ),
                    }
                )
                for row in rows
            )
            if name in updates and updates[name] is not None
            else rows,
        )
        for name, rows in shared.items()
    )


def _slice_commands(previous, values):
    design = previous.design
    slices = design.get("slices") if isinstance(design, Mapping) else None
    current = (
        slices.get(values.slice)
        if isinstance(slices, Mapping) and isinstance(values.slice, str)
        else None
    )
    patch = normalize_input(SLICE_DESIGN, values.design).value
    return verification_commands(
        {
            **(current if isinstance(current, Mapping) else _empty_owner.EMPTY),
            **(patch if isinstance(patch, Mapping) else _empty_owner.EMPTY),
        },
        f"design.slices.{values.slice or 'new'}",
    )


def prepare_slice(
    previous: Handoff,
    values: SliceValues,
    *,
    programs: ProgramResolution = _empty_owner.EMPTY,
    rules,
):
    values = replace(values, design=normalize_input(SLICE_DESIGN, values.design).value)
    observation, design_values, paradigm, slice, cites = (
        values.observation,
        values.design,
        values.paradigm,
        values.slice,
        values.cites,
    )
    prior_design = previous.design
    selected = (
        paradigm
        if paradigm is not None
        else prior_design
        if isinstance(prior_design, UnavailableInput)
        else (prior_design or {}).get("paradigm")
    )
    observed = checked(
        observation,
        _check(TEXT, observation, "--observation") if observation is not None else (),
    )
    supplied = (
        *(observed.defects if isinstance(observed, Refused) else ()),
        *_check(SLICE_PATCH, design_values, f"design.slices.{slice or 'new'}"),
    )
    resolved = _resolve_slice_values(previous, values, supplied)
    prose_slice = isinstance(resolved, Built) and is_prose_only(resolved.value.design)
    design_path = f"design.slices.{slice or 'new'}"
    promise_plan = _slice_promises(previous, values)
    defects = (
        *supplied,
        *(
            resolved.defects
            if isinstance(resolved, Refused)
            else _unit_defects(resolved)
        ),
        *(
            _check(DESIGN.index["paradigm"], selected, "--paradigm")
            if selected
            else (
                _invalid(
                    "--paradigm", "The first slice needs its design paradigm.", True
                ),
            )
        ),
        *(
            (
                _check(SLICE_PATCH, resolved.value.design, design_path)
                + (
                    ()
                    if prose_slice
                    else _required_slice_defects(design_path, resolved.value.design)
                )
            )
            if isinstance(resolved, Built)
            else ()
        ),
        *(
            _oracle_on_prose(_supplied_oracle_fields(values.design), _flag_site(slice))
            if prose_slice
            else ()
        ),
        *(
            _check(
                PUBLIC_ORACLE,
                _empty_owner.EMPTY,
                f"design.slices.{slice}.public_oracle",
            )
            if isinstance(resolved, Built)
            and isinstance(promise_plan, Built)
            and not prose_slice
            and "public_oracle" not in resolved.value.design
            and (promise_plan.value.supplied or promise_plan.value.cited)
            else ()
        ),
        *(
            _references(
                PUBLIC_ORACLE,
                {"promises": cites},
                _prior_references(previous),
                "--cites",
            )
            if _prior_references(previous) is not None
            else ()
        ),
        *_slice_problems(
            slice,
            None
            if isinstance(prior_design, UnavailableInput)
            or isinstance(
                (prior_design or _empty_owner.EMPTY).get("slices"), UnavailableInput
            )
            else _prior_references(previous),
        ),
        *(
            promise_plan.defects
            if isinstance(promise_plan, Refused)
            else _unit_defects(promise_plan)
        ),
        *_slice_observation_problems(previous, slice, observed),
        *_slice_citation_problems(previous, values),
        *_program_problems(_slice_commands(previous, values), programs),
    )
    if defects:
        return checked(None, defects)
    values = replace(resolved.value, paradigm=selected)
    observation = values.observation
    product = (
        expanded(PRODUCT, previous.product, previous.facts) if previous.product else {}
    )
    missing = _unavailable(product)
    if missing is not None:
        return checked(None, (missing.defect,))
    intent = values.intent
    observations = {
        row["id"]: observation if row["id"] == slice else row["observation"]
        for row in product.get("slices", ())
    }
    slices = tuple(
        {
            **row,
            **(
                {
                    "depends_on": tuple(
                        observations[identity] for identity in row["depends_on"]
                    )
                }
                if "depends_on" in row
                else {}
            ),
        }
        for row in product.get("slices", ())
    )
    updated_slices = (
        [{**row, **intent} if row["id"] == slice else row for row in slices]
        if slice
        else [*slices, intent]
    )
    promise_rows = promise_plan.value.payload(product.get("promises", ()))
    promise_product = {**product, "promises": promise_rows}
    projected_promises = _project_product_promises(promise_product, previous)
    if isinstance(projected_promises, UnavailableInput):
        return checked(None, (projected_promises.defect,))
    references = promise_plan.value.references(projected_promises)
    if slice is None:
        coverage = slice_promise_problems(
            {"promises": references},
            tuple(row["id"] for row in projected_promises),
            "product.slice",
        )
        if coverage:
            return checked(None, coverage)
    updated_slices = [
        {**row, "promises": references}
        if references
        and ((slice and row.get("id") == slice) or (not slice and row is intent))
        else row
        for row in updated_slices
    ]
    payload = {
        **promise_product,
        "slices": updated_slices,
    }
    product_result = _prepare_decoded(
        previous,
        _RoleApplication("product", slice, "slice set"),
        inspect_output(
            "product",
            serialize(
                _freeze_owner.freeze(
                    {
                        "outcome": "accepted",
                        "diagnostic": "",
                        "payload": payload,
                    }
                )
            ),
            rules=rules,
        ),
        rules=rules,
    )
    if isinstance(product_result, Refused):
        return product_result
    return Built(
        PreparedHandoff(
            lambda: _apply_slice(
                previous,
                values,
                product_result.value,
                promise_plan.value,
            )
        )
    )


def _apply_slice(previous, values, product, promises):
    current = _candidate_part(previous, "product", product.output.payload, None)
    selected, design_values = values.paradigm, values.design
    identity = values.slice or next(
        row["id"]
        for row in current.product["slices"]
        if current.facts[row["observation"]] == values.observation
    )
    prose_slice = is_prose_only(design_values)
    raw = {
        name: child
        for name, child in design_values.items()
        if not (prose_slice and name in _PROSE_FORBIDDEN)
    }
    public = design_values.get("public_oracle") or _empty_owner.EMPTY
    if prose_slice:
        public = {
            name: child
            for name, child in public.items()
            if name not in _PROSE_PUBLIC_FORBIDDEN
        }
    references = promises.references(
        expanded(
            PRODUCT.index["promises"],
            current.product.get("promises", ()),
            current.facts,
        )
    )
    if "public_oracle" in design_values or references:
        raw["public_oracle"] = {**public, "promises": references}
    built, facts, counters = _build(
        SLICE_DESIGN, raw, None, current.facts, current.counters
    )
    design = _freeze_owner.freeze(
        {
            **(current.design or {}),
            "paradigm": selected,
            "shared": _slice_membership(
                (current.design or {}).get("shared", _empty_owner.EMPTY),
                identity,
                values,
            ),
            "slices": {**(current.design or {}).get("slices", {}), identity: built},
        }
    )
    acceptance, facts, counters = _acceptance_for_design(
        current.acceptance, design, current.product, facts, counters
    )
    candidate = replace(
        current, design=design, facts=facts, counters=counters, acceptance=acceptance
    )
    candidate, notices = _withdraw_references(previous, candidate, "slice set")
    withdrawn = _prose_withdrawals(previous, identity, built) if prose_slice else ()
    return validate(_prune(replace(candidate, withdrawals=(*withdrawn, *notices))))


def snapshot_adrs(handoff, snapshot):
    if handoff.design is None:
        return handoff
    return _prune(
        replace(
            handoff, design=_freeze_owner.freeze({**handoff.design, "adrs": snapshot})
        )
    )


def parse_slice_id(value, required=False):
    """Parse slice identities at the shared invocation and role boundary."""
    if isinstance(value, UnavailableInput):
        return checked(None, (value.defect,))
    if value is None:
        return checked(None, (missing_flag("slice"),) if required else ())
    scalar = _check(LINE, value, "--slice")
    return checked(value, scalar or _id_defects("S", value, "--slice"))


def _slice_problems(value, references, required=False):
    scalar = parse_slice_id(value, required)
    if isinstance(scalar, Refused):
        return scalar.defects
    if scalar.value is None or references is None or references.slices is None:
        return ()
    if not _reference_available(scalar.value, references):
        return ()
    return (
        (
            Defect(
                f"DanglingReference: --slice {scalar.value}",
                "No slice has this id.",
                "Use an existing slice identity assigned by nwdes.",
            ),
        )
        if scalar.value not in references.slices
        else ()
    )


@dataclass(frozen=True)
class InvocationInput:
    verb: str
    action: str | None
    values: _record_owner.Record
    roots: Built | Refused
    scope: Built | Refused
    defects: tuple[Defect, ...]


_REPEATED_FLAGS = (
    "command",
    "support",
    "create",
    "extend",
    "promise",
    "cites",
    "handoff",
)
_SCALAR_FLAGS = (
    "repo_root",
    "project_root",
    "feature",
    "epic",
    "request",
    "size",
    "value",
    "delta",
    "reason",
    "slice",
    "observation",
    "paradigm",
    "oracle",
    "report",
    "mutants",
    "stimulus",
    "expected",
    "falsifier",
    "kind",
)
_EXTRA_FLAG_SPECS = (
    ("support", _spec_builders_owner.array(LINE), "--support"),
    ("create", _spec_builders_owner.array(LINE), "--create"),
    ("extend", _spec_builders_owner.array(LINE), "--extend"),
    ("promise", _spec_builders_owner.array(TEXT), "--promise"),
    ("cites", _spec_builders_owner.array(PROMISE_REFERENCE), "--cites"),
    (
        "decision",
        _spec_builders_owner.array(_spec_owner.Spec("reference", ("D",))),
        "--decision",
    ),
    (
        "constraint",
        _spec_builders_owner.array(_spec_owner.Spec("reference", ("K",))),
        "--constraint",
    ),
)
_FLAG_SPEC_INDEX = MappingProxyType(
    {name: (spec, path) for name, spec, path in (*FLAG_SPECS, *_EXTRA_FLAG_SPECS)}
)
_INVOCATION_DEFAULTS = _record_owner.Record(
    (
        *(
            (name, None)
            for name in (*_SCALAR_FLAGS, "previous", "new", "decision", "constraint")
        ),
        *((name, ()) for name in _REPEATED_FLAGS),
        ("product", False),
    )
)
_REQUIRED_FLAGS = MappingProxyType(
    {
        "feature": ("request", "size", "value"),
        "work": ("size", "value"),
        "slice": (
            "observation",
            "oracle",
            "stimulus",
            "expected",
            "falsifier",
            "command",
        ),
        "acceptance": ("slice",),
        "schema": ("handoff",),
        "delta": ("previous", "new"),
    }
)
_ACTIVE_FLAGS = MappingProxyType(
    {
        "feature": frozenset(("request", "size", "value")),
        "work": frozenset(("size", "value")),
        "slice": frozenset(
            (
                "observation",
                "paradigm",
                "oracle",
                "stimulus",
                "expected",
                "falsifier",
                "command",
                "report",
                "mutants",
                "support",
                "create",
                "extend",
                "promise",
                "cites",
                "decision",
                "constraint",
            )
        ),
    }
)


_ORACLE_FLAGS = frozenset(("oracle", "stimulus", "expected", "falsifier", "command"))


def _required_flags(verb, action, slice=None):
    return (
        ()
        if verb == "slice" and slice is not None
        else (("delta", "reason") if action == "set" else ())
        if verb == "rework"
        else _REQUIRED_FLAGS.get(verb, ())
    )


def _unit_defects(value):
    if isinstance(value, UnavailableInput):
        return (value.defect,)
    children = (
        value.values()
        if isinstance(value, Mapping)
        else value
        if isinstance(value, (tuple, list))
        else ()
    )
    return tuple(defect for child in children for defect in _unit_defects(child))


def invocation(verb, action, flags, project_root_is_directory=True):
    """Produce argv units without I/O; roots and scope fail independently."""
    required = frozenset(_required_flags(verb, action, flags.get("slice")))
    if verb == "slice" and prose.prose_only(
        (*(flags.get("create") or ()), *(flags.get("extend") or ()))
    ):
        required -= _ORACLE_FLAGS
    active = (
        (frozenset(("delta", "reason")) if action == "set" else frozenset())
        if verb == "rework"
        else _ACTIVE_FLAGS.get(verb, frozenset())
    )

    def unit(name, default):
        value = flags.get(name, default)
        if name in required and not value:
            return UnavailableInput(missing_flag(name))
        if name == "slice" and verb in (
            "work",
            "rework",
            "slice",
            "schema",
            "acceptance",
        ):
            scalar = parse_slice_id(value, required=name in required)
            return (
                UnavailableInput(scalar.defects[0])
                if isinstance(scalar, Refused)
                else scalar.value
            )
        if name in active and value is not None:
            spec, path = _FLAG_SPEC_INDEX[name]
            return _flag_unit(spec, value, path)
        return _freeze_owner.freeze(value)

    values = _record_owner.Record(
        (name, unit(name, default)) for name, default in _INVOCATION_DEFAULTS.items()
    )
    root_problems = (
        *(
            defect
            for name in ("repo_root", "project_root")
            for defect in _unit_defects(values[name])
        ),
        *(
            (
                Defect(
                    "MissingFact: --project-root",
                    "The project root is not an existing directory.",
                    "Supply the existing project configuration root.",
                ),
            )
            if verb not in ("schema", "delta")
            and not isinstance(values["project_root"], UnavailableInput)
            and not project_root_is_directory
            else ()
        ),
    )
    roots = checked(
        (flags.get("repo_root"), flags.get("project_root")),
        root_problems if verb not in ("schema", "delta") else (),
    )
    scope = (
        Built(None)
        if verb in ("schema", "delta")
        else build_scope("Project")
        if values["product"]
        else build_scope(
            "Feature" if values["feature"] else "Epic",
            values["feature"] or values["epic"],
        )
        if values["feature"] or values["epic"]
        else checked(None, (missing_flag("feature/--epic"),))
    )
    problems = checked(
        None,
        (
            *_unit_defects(values),
            *(root_problems if verb != "delta" else ()),
            *(scope.defects if isinstance(scope, Refused) else ()),
            *_report_defects(verb, flags),
        ),
    )
    return InvocationInput(
        verb,
        action,
        values,
        roots,
        scope,
        problems.defects if isinstance(problems, Refused) else (),
    )


def _invocation_slice(values):
    return SliceValues(
        observation=values["observation"],
        paradigm=values["paradigm"],
        slice=values["slice"],
        promises=values["promise"],
        cites=values["cites"],
        decisions=values["decision"],
        constraints=values["constraint"],
        design=_record_owner.Record(
            (
                ("oracle", values["oracle"]),
                ("verification", values["command"]),
                ("supports", values["support"]),
                *(() if values["report"] is None else (("report", values["report"]),)),
                *(
                    ()
                    if values["mutants"] is None
                    else (("mutants", values["mutants"]),)
                ),
                (
                    "targets",
                    tuple(
                        _record_owner.Record((("path", path), ("change", change)))
                        for name, change in (("create", "Create"), ("extend", "Extend"))
                        for path in values[name]
                    ),
                ),
                (
                    "public_oracle",
                    _record_owner.Record(
                        (name, values[name])
                        for name in ("stimulus", "expected", "falsifier")
                    ),
                ),
            )
        ),
    )


def _prior_references(previous):
    if isinstance(previous, _record_owner.Record) and "reference_units" in previous:
        return previous["reference_units"]
    return previous._references


def _invocation_source(prior, scope):
    if prior is None:
        return None
    if isinstance(prior.result, Built):
        return prior.result.value
    return _record_owner.Record(
        (
            *prior.record_parts().items(),
            ("request", prior.part("request")),
            ("work", prior.part("work")),
            ("counters", prior.part("counters")),
            ("scope", scope),
            ("reference_units", prior.references),
        )
    )


def invocation_commands(call, prior, output=None):
    if not isinstance(call.roots, Built) or not isinstance(call.scope, Built):
        return ()
    if call.verb == "design":
        return (
            _design_commands(output.payload)
            if output is not None and output.outcome == "accepted"
            else ()
        )
    if call.verb != "slice":
        return ()
    source = _invocation_source(prior, call.scope.value)
    return (
        _slice_commands(source, _invocation_slice(call.values))
        if source is not None
        else ()
    )


def _invocation_transition(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    call, previous, output, programs, resolution=_empty_owner.EMPTY, *, rules
):
    values = call.values
    verb = call.verb
    if verb == "feature":
        return prepare_feature(
            previous,
            values["request"],
            call.scope.value if isinstance(call.scope, Built) else None,
            values["size"],
            values["value"],
        )
    if verb in ROLE_SCHEMAS:
        if output is None:
            return checked(
                None, (_invalid(verb, "Role output bytes were not supplied.", True),)
            )
        return _prepare_decoded(
            previous,
            _RoleApplication(verb, values["slice"], call.action),
            output,
            programs=programs,
            resolution=resolution,
            rules=rules,
        )
    if verb == "work":
        return prepare_work(
            previous,
            {"size": values["size"], "value": values["value"]},
            values["slice"],
        )
    if verb == "rework":
        return prepare_work(
            previous,
            {"delta": values["delta"], "reason": values["reason"]}
            if call.action == "set"
            else None,
            values["slice"],
            rework=True,
        )
    if verb == "slice":
        return prepare_slice(
            previous, _invocation_slice(values), programs=programs, rules=rules
        )
    return Built(PreparedHandoff(lambda: Built(previous)))


def prepare_invocation(  # noqa: PLR0913 - the coverage rule values are a declared input the rule decisions read as a value
    call: InvocationInput,
    previous: HandoffInput | None,
    output=None,
    *,
    programs: ProgramResolution = _empty_owner.EMPTY,
    resolution=_empty_owner.EMPTY,
    rules,
):
    """Inspect all produced argv/prior units; expose construction only after refusal is empty."""
    readable = isinstance(call.roots, Built) and isinstance(call.scope, Built)
    decoded = (
        (
            output
            if isinstance(output, RoleInput)
            else inspect_output(call.verb, output, rules=rules)
        )
        if call.verb in ROLE_SCHEMAS
        and output is not None
        and isinstance(call.roots, Built)
        else None
    )
    prior = previous if readable else None
    prior_problems = (
        prior.result.defects
        if prior is not None and isinstance(prior.result, Refused)
        else ()
    )
    missing = (
        (
            Defect(
                f"FeatureUnknown: {getattr(call.scope.value, 'id', 'project')}",
                "No handoff exists for this scope.",
                "Create the feature with feature new first.",
            ),
        )
        if readable and prior is None and call.verb != "feature"
        else ()
    )
    source = _invocation_source(prior, call.scope.value) if readable else None
    if source is not None or (readable and prior is None and call.verb == "feature"):
        result = _invocation_transition(
            call, source, decoded, programs, resolution, rules=rules
        )
    elif (
        call.verb in ROLE_SCHEMAS
        and output is not None
        and isinstance(call.roots, Built)
    ):
        result = checked(
            decoded.payload,
            _output_problems(
                _RoleApplication(call.verb, call.values["slice"], call.action),
                decoded,
                None,
                rules=rules,
            ),
        )
    else:
        result = checked(None, _unit_defects(call.values))
    problems = (
        *call.defects,
        *prior_problems,
        *missing,
        *(result.defects if isinstance(result, Refused) else ()),
    )
    refused = checked(None, problems)
    return (
        InvocationRefused(refused.refusal, decoded)
        if isinstance(refused, Refused)
        else result
    )

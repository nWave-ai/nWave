"""The configuration that binds the nwcore schema engine to the nwdes vocabulary.

The engine (nwcore.domain.schema) owns the algorithms and names no step, role or tool. This module supplies its rules:
the identity letters, the leaf grammars and every remedy text a refusal carries. The schema declarations and the
transitions in nwdes.handoff import the bound entry points; each engine function takes the rules as its leading
argument, so the binding is the only place the rules meet the engine.
"""

import re
from functools import partial
from types import MappingProxyType

from nwcore.domain.schema import build as _build_engine
from nwcore.domain.schema import check as _check_engine
from nwcore.domain.schema import identity as _identity_engine
from nwcore.domain.schema import identity_defects as _identity_defects_engine
from nwcore.domain.schema import locations as _locations_engine
from nwcore.domain.schema import ownership as _ownership_engine
from nwcore.domain.schema import references as _references_engine
from nwcore.domain.schema import retained as _retained_engine
from nwcore.domain.schema import retention as _retention_engine
from nwcore.domain.schema import value_problem as _value_problem
from nwcore.domain.schema.schema_rules import SchemaRules
from nwcore.domain.schema.spec import Spec


IDENTITY_PATTERN = re.compile(r"([FPSBLNCYTEDK])[1-9][0-9]*")
FACT_IDENTITY = re.compile(r"F[1-9][0-9]*")
INVALID_TEXT = re.compile("[\\x00\\ud800-\\udfff]")
LINE_BOUNDARY = re.compile("[\\n\\r\\v\\f\\x1c\\x1d\\x1e\\x85\\u2028\\u2029]")
OBLIGATION_KEY = re.compile(r"[LT][1-9][0-9]*(?:/F[1-9][0-9]*)?")
ADR_PREFIX_PATTERN = r"[A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*"
ADR_PREFIX = re.compile(ADR_PREFIX_PATTERN)
ADR_STATUS_PATTERN = r"Proposed|Accepted|Superseded by [A-Z0-9-]+"
REFERENCE = Spec("reference")
OBSERVATION = "observation"


def _draft_reference_ok(spec, value):
    return (
        any(
            re.fullmatch(re.escape(prefix) + r"[1-9][0-9]*", value)
            for prefix in spec.members
        )
        is not None
    )


def _obligation_ok(spec, value):
    return OBLIGATION_KEY.fullmatch(value) is not None


def _reference_ok(spec, value):
    return IDENTITY_PATTERN.fullmatch(value) is not None or (
        not spec.members and value == OBSERVATION
    )


def _prefix_ok(spec, value):
    return not value or ADR_PREFIX.fullmatch(value) is not None


def _adr_status_ok(spec, value):
    return (
        isinstance(value, str) and re.fullmatch(ADR_STATUS_PATTERN, value) is not None
    )


TEXT_LEAVES = MappingProxyType(
    {
        "draft_reference": (
            _draft_reference_ok,
            "Expected an assigned draft-local observation id.",
        ),
        "obligation": (
            _obligation_ok,
            "Expected an assigned obligation key: L<n>, L<n>/F<n> or T<n>.",
        ),
        "reference": (_reference_ok, "Expected an assigned record id."),
        "prefix": (
            _prefix_ok,
            "Use an uppercase ADR prefix with uppercase hyphen-separated segments, or the empty prefix.",
        ),
    }
)

SPELLINGS = MappingProxyType({"adr_status": _adr_status_ok})

RULES = SchemaRules(
    identity=IDENTITY_PATTERN,
    fact_kind="F",
    fact_identity=FACT_IDENTITY,
    invalid_text=INVALID_TEXT,
    line_boundary=LINE_BOUNDARY,
    default_how="Record the value with the role verb's typed flags and declared choices; use its --help or the generated prompt's verb reference.",
    fact_how="Use a fact assigned by nwdes.",
    reference_how="Use identities already assigned by nwdes.",
    table_how="Use an identity assigned by nwdes for this keyed part.",
    invented_identity="The role cannot invent id {identity}.",
    invented_how="Omit id to create a record or use an existing id.",
    retained_parent_how=(
        "Return this refusal to the same author for a complete corrected "
        "envelope. An id belongs only to the list and retained parent that issued "
        "it: to carry this id, return its record in that same list under that same "
        "parent; for a new record here, omit its id so nwdes assigns one. A parent "
        "record without its own id is retained by its complete expanded content, "
        "not its path alone; ids are ignored, absent/empty "
        "optional values are normalized, and list order is content. Changing a "
        "model property statement, atoms, assumptions, mutants or other model "
        "content loses that parent match, so old nested mutant ids cannot be "
        "carried under it. To retain those ids, restore the complete previous "
        "model content under the same owning list. For an intentional model "
        "replacement, keep the revised model and omit all of its old nested ids "
        "so nwdes can assign new ones. Never invent ids, edit the envelope in the "
        "host, or change unrelated records."
    ),
    observation_word=OBSERVATION,
    observation_field="observation",
    dependency_field="depends_on",
    slice_kind="S",
    slice_groups=("depends_on", "slices"),
    content_keyed=frozenset(("D", "K")),
    reference=REFERENCE,
    text_leaves=TEXT_LEAVES,
    spellings=SPELLINGS,
)

invalid = partial(_value_problem.invalid, how=RULES.default_how)
check = partial(_check_engine.check, RULES)
id_defects = partial(_check_engine.id_defects, RULES)
build = partial(_build_engine.build, RULES)
prior_row = partial(_retention_engine.prior_row, RULES)
retained_rows = partial(_retention_engine.retained_rows, RULES)
project_ids = partial(_retention_engine.project_ids, RULES)
intern = partial(_identity_engine.intern, kind=RULES.fact_kind)
reference_available = partial(_references_engine.reference_available, RULES)
references = partial(_references_engine.references, RULES)
table_reference_defects = partial(_references_engine.table_reference_defects, RULES)
record_locations = partial(_locations_engine.record_locations, RULES)
has_retained_id = partial(_retained_engine.has_retained_id, RULES)
mentions_id_kinds = partial(_retained_engine.mentions_id_kinds, RULES)
identity_defects = partial(_identity_defects_engine.identity_defects, RULES)
ownership_defects = partial(_ownership_engine.ownership_defects, RULES, prior_row)

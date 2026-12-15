"""The grammar of the api = 2 tables that are not steps or api = 1 tables, declared as data.

Each TableGrammar names its keys, the declaration its rows become, and what each value must name:
- refers: the declared rows of those tables (role, record, refusal, verb, derivation, template, projection), by their ids;
- vocabulary: a name the composition root registers for that cell kind (predicate, core, judge, derivation, record);
- member_of: a member of the record that the named column holds.
A projection's record may be declared by the pack or registered by the composition root; a section's pick is checked against
the members of its projection's record by row_checks.
A table that holds a record schema (the nested [[record]] form) is read by domain/flow/record_reader.py, not here.
"""

from __future__ import annotations

from nwcore.domain.flow.admit_decl import AdmitDecl
from nwcore.domain.flow.column import Column
from nwcore.domain.flow.derivation_decl import DerivationDecl
from nwcore.domain.flow.flow_refusal import FlowRefusal
from nwcore.domain.flow.projection_decl import ProjectionDecl
from nwcore.domain.flow.receipt_decl import ReceiptDecl
from nwcore.domain.flow.recipe_decl import RecipeDecl
from nwcore.domain.flow.rule import Rule
from nwcore.domain.flow.section_decl import SectionDecl
from nwcore.domain.flow.table_grammar import TableGrammar
from nwcore.domain.flow.verb_decl import VerbDecl


VERB_ACTIONS = ("open", "close", "add", "set", "remove", "abort", "replace")
PROJECTION_FORMATS = ("brief", "plain", "block")
REFERABLE = (
    "role",
    "record",
    "refusal",
    "verb",
    "derivation",
    "template",
    "projection",
)

REFUSAL = TableGrammar(
    name="refusal",
    decl=FlowRefusal,
    columns=(
        Column("id"),
        Column("what"),
        Column("why"),
        Column("how"),
        Column("holes", kind="texts", optional=True),
    ),
    keys=("id",),
)
VERB = TableGrammar(
    name="verb",
    decl=VerbDecl,
    columns=(
        Column("id"),
        Column("role", refers=("role",)),
        Column("record", refers=("record",)),
        Column("action", choices=VERB_ACTIONS),
        Column("core", vocabulary="core"),
        Column("place", optional=True),
        Column("requirement", optional=True),
    ),
    keys=("id",),
    pending="verb flags arrive in a later slice (B3), which reads them; this slice reads none of them",
)
ADMIT = TableGrammar(
    name="admit",
    decl=AdmitDecl,
    columns=(
        Column("scope", vocabulary="scope"),
        Column("order", kind="int"),
        Column("predicate", vocabulary="predicate"),
        Column("args", kind="texts", optional=True),
        Column("refusal", vocabulary="refusal"),
    ),
    keys=("scope", "order"),
)
RULE = TableGrammar(
    name="rule",
    decl=Rule,
    columns=(
        Column("id"),
        Column("scope"),
        Column("member"),
        Column("predicate", vocabulary="predicate"),
        Column("args", kind="texts", optional=True),
        Column("refusal", vocabulary="refusal"),
    ),
    keys=("id",),
)
RECIPE = TableGrammar(
    name="recipe",
    decl=RecipeDecl,
    columns=(
        Column("id"),
        Column("roles", kind="texts", refers=("role",), vocabulary="role"),
        Column("sources", kind="texts", refers=("derivation", "template")),
        Column("task", optional=True),
        Column("admits", kind="texts", optional=True),
        Column("optional", kind="texts", optional=True),
        Column("review_subject", optional=True),
        Column("slice_review_subject", optional=True),
        Column("checks", optional=True, choices=("all-slice-designs",)),
    ),
    keys=("id",),
)
DERIVATION = TableGrammar(
    name="derivation",
    decl=DerivationDecl,
    columns=(
        Column("id"),
        Column("derive", vocabulary="derivation"),
        Column("slot", optional=True),
        Column("format"),
        Column("placeholder", optional=True),
    ),
    keys=("id",),
)
PROJECTION = TableGrammar(
    name="projection",
    decl=ProjectionDecl,
    columns=(
        Column("id"),
        Column("record", refers=("record",), vocabulary="record"),
        Column("path", optional=True),
        Column("label"),
        Column("format", choices=PROJECTION_FORMATS),
    ),
    keys=("id",),
)
SECTION = TableGrammar(
    name="section",
    decl=SectionDecl,
    columns=(
        Column("projection", refers=("projection",)),
        Column("order", kind="int"),
        Column("heading", optional=True),
        Column("pick"),
        Column("core", vocabulary="core", optional=True),
    ),
    keys=("projection", "order"),
)
RECEIPT = TableGrammar(
    name="receipt",
    decl=ReceiptDecl,
    columns=(
        Column("id"),
        Column("record", refers=("record",)),
        Column("path"),
        Column("digest", choices=("sha256",)),
        Column("subject", member_of="record"),
        Column("window", member_of="record"),
        Column("anchor", member_of="record"),
        Column("entries", member_of="record"),
    ),
    keys=("id",),
)

FLOW_TABLES = (
    REFUSAL,
    VERB,
    ADMIT,
    RULE,
    RECIPE,
    DERIVATION,
    PROJECTION,
    SECTION,
    RECEIPT,
)
FLOW_TABLE_KEYS = frozenset(table.name for table in FLOW_TABLES) | {"record"}

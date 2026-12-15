"""The nwdes projections: the frozen flow pack bound to the record schemas and the named cores this package registers.

The pack is read from its generated module (nwdes.flow_data) by the pure flow reader of nwcore, once, on first use; the module
holds decoded data, so no file is read and no TOML is parsed at import. The composition root registers here the records (with
their member schemas) and the cores the pack may name; the reader refuses any name the root does not register.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any

from nwcore.application.flow.bind_projections import bind_projections
from nwcore.application.flow.project import print_sections, render
from nwcore.domain.flow.flow_reader import read_flow_tables
from nwcore.domain.flow.predicates.vocabulary import PREDICATES
from nwcore.domain.flow.render_context import RenderContext
from nwcore.domain.flow.vocabulary import Vocabulary
from nwcore.domain.schema.expand import expanded
from nwcore.mode.kind_registry import CORE_KINDS
from nwcore.result.outcome import Built
from nwcore.text.escaping import escaped
from nwdes import flow_data
from nwdes import handoff as model
from nwdes.destinations import DocumentKind
from nwdes.projection import cores


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.domain.flow.bound_projection import BoundProjection
    from nwcore.domain.flow.flow import Flow


FLOW_SOURCE = "src/nwdes/flow/flow.toml"
BRIEF_PROJECTIONS = {
    DocumentKind.Product: "brief-product",
    DocumentKind.Architecture: "brief-architecture",
    DocumentKind.Acceptance: "brief-acceptance",
}
CHARTER_PROJECTION = "charter"
NO_CHARTER = "None.\n"
SESSION_LOG = (
    "### Session log (append-only)\n\n| Observation | Result |\n| --- | --- |\n"
)

# The members of each registered record, with the schema each member is printed with (None for a member the cores print).
RECORD_MEMBERS: dict[str, dict[str, Any]] = {
    "brief-product": {
        "request": None,
        "work": model.WORK,
        "promises": model.PRODUCT.index["promises"],
        "scope_in": model.PRODUCT.index["scope_in"],
        "decisions": model.PRODUCT.index["decisions"],
        "journey": model.PRODUCT.index["journey"],
        "slices": model.PRODUCT.index["slices"],
    },
    "brief-architecture": {
        "paradigm": None,
        "shared": model.SHARED_RECORDS,
        "slices": model.DESIGN.index["slices"],
        "adrs": None,
    },
    "brief-acceptance": {
        "acceptance": model.CANONICAL_SCHEMAS["acceptance"],
        "expectations": model.EXPECTATIONS,
        "charter": None,
        "examination": model.CANONICAL_SCHEMAS["examination"],
    },
    "charter": {
        "intent": None,
        "exploration": None,
        "positive": None,
        "negative": None,
    },
    "examination": {
        "scope": None,
        "promises": None,
        "slices": None,
        "charter": None,
        "expectations": None,
        "workspace": None,
    },
    "review": {
        "acceptance_document": None,
        "paths": None,
        "architecture_document": None,
        "slices": None,
        "diff": None,
    },
}


def charter_block(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    """The charter of a packet: its sections at level three, or none."""
    charter = view[pick]
    if charter is None:
        return NO_CHARTER
    return render(bound()[CHARTER_PROJECTION], charter, context, level=3)


def charter_section(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    """The charter of a brief: a legacy charter per slice at level four, or the one charter and its session log."""
    charter = view[pick]
    if charter is None:
        return NO_CHARTER
    facts = context.facts
    projection = bound()[CHARTER_PROJECTION]
    if charter["kind"] == "LegacySlices":
        return "".join(
            "### Legacy "
            + escaped(identity)
            + "\n\n"
            + render(
                projection, expanded(model.CHARTER, value, facts), context, level=4
            )
            for identity, value in charter["slices"].items()
        )
    return (
        render(projection, expanded(model.CHARTER, charter, facts), context, level=3)
        + SESSION_LOG
    )


CORES: dict[str, Callable[..., str]] = {
    **cores.CORES,
    "charter_block": charter_block,
    "charter_section": charter_section,
}
# The derivations a recipe row may name: the three source kinds a prompt reads, then the derivations nwdes registers for its
# prompts. prompts.py binds each registered name to its function and refuses to load when the two sets differ.
PROMPT_SOURCE_KINDS = ("path", "input", "questions")
# The roles a recipe row may name: the closed role set of the prompt recipes. commits.py guards it against its Role enum.
PROMPT_ROLES = frozenset(
    (
        "nw-product-owner",
        "nw-solution-architect",
        "nw-acceptance-designer",
        "nw-user-examiner",
        "nw-software-crafter",
        "nw-functional-software-crafter",
        "nw-software-crafter-reviewer",
        "nw-acceptance-designer-reviewer",
        "nw-solution-architect-reviewer",
        "nw-product-owner-reviewer",
    )
)
PROMPT_DERIVATIONS = frozenset(
    (
        "acceptance_index",
        "asks",
        "atd_obligations",
        "atd_owed",
        "atd_properties",
        "authority/architect",
        "authority/atd",
        "authority/craft",
        "authority/po",
        "authority/prefactor",
        "authority/review",
        "charter_slices",
        "craft_view",
        "current_design",
        "current_product",
        "examine_level_line",
        "examine_rework",
        "expectation_form",
        "fixed",
        "header",
        "header_with_baseline",
        "implementation_mode",
        "jev_decision",
        "packet/examine",
        "packet/review",
        "prefactoring_verification",
        "questions_examine",
        "reach.architectural_tests",
        "reach.constraints",
        "reach.contract_tests",
        "request_size",
        "review_properties",
        "verification",
    )
)
# The coverage rule rows name a predicate of the closed vocabulary and a refusal id whose wording handoff prints (the wording
# is Python, keyed by id: ADR-CORE-002 OP1 = B and C1 = a).
VOCABULARY = Vocabulary(
    predicates=frozenset(PREDICATES),
    cores=frozenset(CORES),
    refusals=frozenset(model._WORDING),
    derivations=frozenset((*PROMPT_SOURCE_KINDS, *PROMPT_DERIVATIONS)),
    roles=PROMPT_ROLES,
    record_members={
        name: frozenset(members) for name, members in RECORD_MEMBERS.items()
    },
    unschemed_members={
        name: frozenset(member for member, spec in members.items() if spec is None)
        for name, members in RECORD_MEMBERS.items()
    },
)


@functools.cache
def flow() -> Flow:
    """The frozen flow pack of nwdes. A refusal here is a defect of the generated module or of the registration: it is raised."""
    outcome = read_flow_tables(flow_data.FLOW, FLOW_SOURCE, CORE_KINDS, VOCABULARY)
    if not isinstance(outcome, Built):
        raise ValueError(
            "WHAT: the nwdes flow pack is refused: "
            + "; ".join(defect.what for defect in outcome.defects)
            + ". WHY: the projections are read from this pack, and a refused pack prints no document. "
            "HOW: fix the named rows in src/nwdes/flow/flow.toml, run `python -m nwdes.shell.generate_flow_data`, "
            "and commit both files."
        )
    return outcome.value


@functools.cache
def bound() -> Mapping[str, BoundProjection]:
    return bind_projections(flow(), RECORD_MEMBERS, CORES)


def brief_view(kind: DocumentKind, handoff: model.Handoff) -> dict[str, Any]:
    """The members the brief of one kind prints, read from the handoff."""
    if kind is DocumentKind.Product:
        product = handoff.product or {}
        return {
            "request": handoff.request,
            "work": handoff.work,
            "promises": product.get("promises"),
            "scope_in": product.get("scope_in"),
            "scope_out": product.get("scope_out"),
            "decisions": product.get("decisions"),
            "journey": product.get("journey"),
            "slices": product.get("slices"),
        }
    if kind is DocumentKind.Architecture:
        design = handoff.design or {}
        return {
            "paradigm": design.get("paradigm", "None."),
            "shared": design.get("shared"),
            "slices": design.get("slices"),
            "adrs": design.get("adrs", ()),
        }
    return {
        "acceptance": handoff.acceptance,
        "expectations": handoff.expectations,
        "charter": handoff.charter,
        "examination": handoff.examination,
    }


def brief_context(handoff: model.Handoff, wording: Any) -> RenderContext:
    return RenderContext(
        wording, handoff.facts, getattr(handoff.scope, "id", "project")
    )


def brief_sections(kind: DocumentKind, handoff: model.Handoff, wording: Any):
    """The sections of the brief of one kind, each as its heading and its printed body, in order."""
    return print_sections(
        bound()[BRIEF_PROJECTIONS[kind]],
        brief_view(kind, handoff),
        brief_context(handoff, wording),
    )


def render_brief(kind: DocumentKind, handoff: model.Handoff, wording: Any) -> str:
    return render(
        bound()[BRIEF_PROJECTIONS[kind]],
        brief_view(kind, handoff),
        brief_context(handoff, wording),
    )


def render_packet(projection: str, view: Mapping[str, Any], wording: Any) -> str:
    """A packet: the named projection printed from its view, with no title."""
    return render(bound()[projection], view, RenderContext(wording))

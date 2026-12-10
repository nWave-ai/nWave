"""Pure brief rendering, ADR transitions, and compare-before-write plans."""

from __future__ import annotations

import json
import posixpath
import re
from dataclasses import dataclass
from functools import partial

from nwcore.domain.documents import acceptance_table, readable
from nwcore.domain.documents import output as document_output
from nwcore.domain.documents import output_kind as document_kind
from nwcore.domain.documents import output_set as document_set
from nwcore.domain.documents.acceptance_schema import AcceptanceSchema
from nwcore.domain.documents.adr import specs as adr_specs
from nwcore.domain.documents.adr import (
    unavailable,
    wording,
)
from nwcore.domain.documents.deepen import deepen
from nwcore.domain.documents.field_wording import FieldWording
from nwcore.domain.documents.markdown_html import render_html
from nwcore.domain.documents.overview import project_section_rows
from nwcore.domain.documents.overview_wording import OverviewWording
from nwcore.domain.schema.id_order import id_order
from nwcore.domain.schema.normalize import normalize_input
from nwcore.domain.schema.spec_builders import array
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.result.checks import collect
from nwcore.result.outcome import Built, Refused
from nwcore.text.escaping import escaped
from nwcore.text.inline_code import inline
from nwdes import handoff as model
from nwdes.destinations import DocumentKind
from nwdes.destinations import resolve as resolve_destinations
from nwdes.diagrams import describe
from nwdes.projection import layout
from nwdes.schema_engine import ADR_PREFIX_PATTERN, ADR_STATUS_PATTERN


def _adr_unavailable(value):
    return (
        unavailable.Unavailable(value.defect)
        if isinstance(value, UnavailableInput)
        else value
    )


def _adr_body_units(row, path):
    return {
        name: _adr_unavailable(value)
        for name, value in model.adr_body_units(row, path).items()
    }


def _adr_rows(rows, path):
    return normalize_input(array(model.ADR_ROW), rows, path).value


# The release of a published, never built ADR: the only way to drop it, always an explicit act with its authority.
_RELEASE_STEPS = "nwdes design abort, then nwdes design open --from-current, then nwdes design adr remove --at N --amendment-authority TEXT --amendment-reason TEXT (N is the ADR's row position), then add its replacement and run nwdes design close."


# The tool's injection into the nwcore ADR engine: the design row Specs and the wording of its refusals.
ADR_SPECS = adr_specs.AdrSpecs(
    prefix_pattern=ADR_PREFIX_PATTERN,
    status_pattern=ADR_STATUS_PATTERN,
    sections=("Context", "Decision", "Alternatives", "Consequences"),
    row_path="design.adrs",
    wording=wording.AdrWording(
        operator_flag="--by",
        key_flag="--key",
        accept_command="nwdes adr accept",
        status_guidance="Use nwdes design open --from-current to retain the recorded status, or add an accepted successor with nwdes design adr add --supersedes.",
        record_guidance="Record ADR values with nwdes design adr add, then nwdes design close.",
        wording_guidance="Return this refusal to the architect to record distinct ADR wording with nwdes design adr add, then retry nwdes design close.",
        dropped_why="The candidate removes this feature's accepted ADR from design.adrs without an explicit accepted successor.",
        dropped_how='Retain the unchanged ADR with key: "{key}", or declare its accepted replacement with supersedes: "{key}"; or release it if it was never built: '
        + _RELEASE_STEPS,
        immutable_how="Add a new accepted successor with supersedes instead; or release the ADR if it was never built: "
        + _RELEASE_STEPS,
        release_dangling_how='Release the superseded ADR in the same close with nwdes design adr remove --at N --amendment-authority TEXT --amendment-reason TEXT, or keep "{key}" by dropping its removal.',
        release_unpublished_how='Release only ADRs this feature declared; drop the release of "{key}": nwdes design abort, then nwdes design open --from-current.',
    ),
    check_row=model.check_adr_row,
    check_selector=model.check_adr_selector,
    body_units=_adr_body_units,
    prefix_input=model.adr_prefix_input,
    status_input=model.adr_status_input,
    normalize_rows=_adr_rows,
)


@dataclass(frozen=True)
class ProductSection:
    identity: str
    product: str
    architecture: str
    acceptance: str


@dataclass(frozen=True)
class ProductHandoff:
    sections: tuple[ProductSection, ...] = ()


def _brief_document(scope, document_kind, handoff_argument):
    default = next(
        path
        for kind, path in resolve_destinations((), scope).value.briefs
        if kind is document_kind
    )
    return (
        posixpath.join(posixpath.dirname(handoff_argument), posixpath.basename(default))
        if handoff_argument is not None
        else default
    )


def acceptance_document(scope, handoff_argument=None):
    return _brief_document(scope, DocumentKind.Acceptance, handoff_argument)


def architecture_document(scope, handoff_argument=None):
    return _brief_document(scope, DocumentKind.Architecture, handoff_argument)


ACCEPTANCE_SCHEMA = AcceptanceSchema(
    row_key="disposition",
    covers_key="covers",
    kind_key="kind",
    test_key="test",
    test_path_key="test_path",
    owner_key="owner",
    obligations_key="obligations",
    tested_kind="Tested",
    not_tested_label="NotTested owner",
    empty_text="Rows: None.\n",
)


def acceptance_index(scope, identity, rows, *, handoff_argument=None):
    document = acceptance_document(scope, handoff_argument)
    return (
        "Acceptance: "
        + inline(document)
        + " ### "
        + identity
        + "; read via file tool. Rows: locator/owner, covers, obligations.\n"
        + acceptance_table.acceptance_rows(ACCEPTANCE_SCHEMA, rows)
    )


FIELD_WORDING = FieldWording(
    order=id_order,
    governed=(model.SHARED_DECISION, model.SHARED_CONSTRAINT),
    labels={"work": "Slice work"},
)


def render_markdown(handoff, kind, register=()):
    return layout.render_brief(kind, handoff, FIELD_WORDING)


def _brief_page(kind, output, brand, readable_language):
    """The HTML page of one brief; the readable product page refuses a broken diagram."""
    markdown = output.data.decode("utf-8")
    path = output.path[:-3] + ".html"
    if readable_language is None or kind is not DocumentKind.Product:
        return Built(
            document_output.Output(
                document_kind.OutputKind.Html,
                path,
                render_html(markdown, brand).encode("utf-8"),
            )
        )
    page = readable.readable_html(markdown, brand, readable_language, describe=describe)
    if isinstance(page, Refused):
        return page
    return Built(
        document_output.Output(
            document_kind.OutputKind.Html, path, page.value.encode("utf-8")
        )
    )


def feature_outputs(
    handoff, destinations, brand, adr_files=(), *, readable_language=None
):
    """The outputs of one feature. Refused, with no output at all, when a readable diagram breaks its rule."""
    briefs = tuple(
        document_output.Output(
            document_kind.OutputKind.Markdown,
            path,
            render_markdown(handoff, kind).encode("utf-8"),
        )
        for kind, path in destinations.briefs
    )
    gate = readable.briefs_gate(
        (
            (path, output.data.decode("utf-8"))
            for (_, path), output in zip(destinations.briefs, briefs, strict=True)
        ),
        readable_language,
        describe=describe,
    )
    if isinstance(gate, Refused):
        return gate
    pages = collect(
        partial(_brief_page, kind, output, brand, readable_language)
        for (kind, _), output in zip(destinations.briefs, briefs, strict=True)
        if destinations.html_pages
    )
    if isinstance(pages, Refused):
        return pages
    return Built(
        document_set.OutputSet(
            (
                *adr_files,
                *briefs,
                *pages.value,
                document_output.Output(
                    document_kind.OutputKind.Handoff,
                    destinations.handoff,
                    model.serialize(handoff),
                ),
            )
        )
    )


def rebuild_section(product: ProductHandoff, handoffs) -> ProductHandoff:
    """Rebuild structured sections rather than patching rendered Markdown."""
    sections = {section.identity: section for section in product.sections}
    updates = {
        getattr(handoff.scope, "id", "project"): ProductSection(
            getattr(handoff.scope, "id", "project"),
            *(
                "".join(
                    f"### {name}\n\n{deepen(content)}"
                    for name, content in layout.brief_sections(
                        kind, handoff, FIELD_WORDING
                    )
                )
                for kind in DocumentKind
            ),
        )
        for handoff in handoffs
    }
    return ProductHandoff(
        tuple(value for _, value in sorted({**sections, **updates}.items()))
    )


def project_outputs(previous, handoffs, destinations, brand):
    product = rebuild_section(previous, handoffs)
    briefs = tuple(
        document_output.Output(
            document_kind.OutputKind.Markdown,
            path,
            (
                f"# {kind.value} brief: project\n\n"
                + "".join(
                    f"## {escaped(section.identity)}\n\n"
                    + getattr(section, kind.value.lower())
                    for section in product.sections
                )
            ).encode("utf-8"),
        )
        for kind, path in destinations.briefs
    )
    pages = (
        ()
        if not destinations.html_pages
        else tuple(
            document_output.Output(
                document_kind.OutputKind.Html,
                output.path[:-3] + ".html",
                render_html(output.data.decode("utf-8"), brand).encode("utf-8"),
            )
            for output in briefs
        )
    )
    data = {
        "sections": [
            {
                "identity": section.identity,
                "product": section.product,
                "architecture": section.architecture,
                "acceptance": section.acceptance,
            }
            for section in product.sections
        ]
    }
    canonical = (
        json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    return document_set.OutputSet(
        (
            *briefs,
            *pages,
            document_output.Output(
                document_kind.OutputKind.Handoff, destinations.handoff, canonical
            ),
        )
    )


OVERVIEW_NAME = "overview"
PRODUCT_FILES = ("vision.md", "backlog.md")
NOT_STATED = "not stated"
_TITLE_IDENTIFIER = re.compile(r"(?:ADR-)?(?:[A-Z][A-Z0-9]*-)?[0-9]{3}:?\s+")
_STATUS_LINE = re.compile(r"\*{0,2}Status\*{0,2}:\s*(.+)")

OVERVIEW_WORDING = OverviewWording(
    overview_name=OVERVIEW_NAME,
    product_files=PRODUCT_FILES,
    not_stated=NOT_STATED,
    title_identifier=_TITLE_IDENTIFIER,
    status_line=_STATUS_LINE,
    tool="nwdes",
    rerun="nwdes document --overview",
)


def parse_product(data):
    parsed = model.parse_json(data, "project handoff", "HandoffInvalid")
    if isinstance(parsed, Refused):
        return parsed
    rows = project_section_rows(parsed.value, OVERVIEW_WORDING)
    if isinstance(rows, Refused):
        return rows
    return Built(ProductHandoff(tuple(ProductSection(**row) for row in rows.value)))

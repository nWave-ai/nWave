"""The pure renderer of the nwexpress wording modules: one layer's source text in, its frozen module text out.

Each layer has one source file in the tool's wording folder and one generated module in configuration. SPEC is the one
declaration of what the domain reads from each layer: every (section, key) with the placeholders its sentence fills. A source
that declares another key, lacks one, or uses a placeholder the domain does not fill is refused, so a wrong row fails the build
instead of a refusal at run time. The frozen module is rendered by the one nwcore generator (render_catalog_module), the same one
that freezes nwdes' grammar and nwcore's review questions.
"""

from __future__ import annotations

import tomllib
from string import Formatter
from types import MappingProxyType

from nwcore.domain.command_catalog.render_module import render_catalog_module
from nwcore.result.outcome import Refused
from nwexpress.domain.configuration_refusal import configuration_refusal


COMMAND = "python -m nwexpress.infrastructure.generate_wording"
# A literal sentence: the domain reads it unformatted, so its braces are text and it has no placeholder.
LITERAL = None
SPEC = MappingProxyType(
    {
        "class_decision": MappingProxyType(
            {
                ("reader", "subject"): (),
                ("reader", "reader_place"): (),
                ("reader", "lead"): (),
                ("refusal", "how"): ("example",),
            }
        ),
        "examine_level": MappingProxyType({("section", "text"): ("line",)}),
        "edge_matrix": MappingProxyType(
            {
                ("refusal", "no_id"): ("subject",),
                ("refusal", "malformed"): ("item", "detail"),
                ("refusal", "unknown_pair"): ("item", "identifier"),
                ("refusal", "missing_pairs"): ("missing",),
            }
        ),
        "sentence_coverage": MappingProxyType(
            {
                ("problem", "not_sentence"): ("item",),
                ("problem", "no_arrow"): ("identifier",),
                ("problem", "short_reason"): ("identifier",),
                ("problem", "empty_name"): ("identifier",),
                ("problem", "unknown_promise"): ("identifier", "detail"),
                ("what", "invalid"): ("problems",),
                ("what", "lacking"): ("sentences",),
                ("what", "sentence"): ("identifier", "text"),
            }
        ),
        "declared_keys": MappingProxyType(
            {
                ("consent", "object_why"): LITERAL,
                ("consent", "example"): LITERAL,
                ("consent", "example_suffix"): LITERAL,
                ("consent", "unreadable_why"): LITERAL,
                ("state_strategy", "object_why"): LITERAL,
                ("state_strategy", "example"): LITERAL,
                ("state_strategy", "example_suffix"): LITERAL,
                ("state_strategy", "unreadable_why"): LITERAL,
                ("review_rounds", "object_why"): LITERAL,
                ("review_rounds", "example"): LITERAL,
                ("review_rounds", "example_suffix"): LITERAL,
                ("review_rounds", "unreadable_why"): LITERAL,
                ("examine_level", "object_why"): LITERAL,
                ("examine_level", "example"): LITERAL,
                ("examine_level", "example_suffix"): LITERAL,
                ("examine_level", "unreadable_why"): LITERAL,
                ("skills_directory", "object_why"): LITERAL,
                ("skills_directory", "example"): LITERAL,
                ("skills_directory", "example_suffix"): LITERAL,
                ("skills_directory", "unreadable_why"): LITERAL,
                ("prose_roots", "object_why"): LITERAL,
                ("prose_roots", "example"): LITERAL,
                ("prose_roots", "example_suffix"): LITERAL,
                ("prose_roots", "unreadable_why"): LITERAL,
                ("review_class_decision", "meaning"): LITERAL,
                ("request_domains", "meaning"): LITERAL,
            }
        ),
    }
)
LAYERS = tuple(SPEC)


def source_name(layer: str) -> str:
    return f"{layer}.toml"


def module_name(layer: str) -> str:
    return f"wording_{layer}.py"


def render_wording(layer: str, toml_text: str) -> str:
    """The frozen module text of one layer for one text of its source: pure, so the drift law compares it in memory.

    Raises the ConfigurationMalformed refusal when the source does not declare exactly what the domain reads.
    """
    source = f"src/nwexpress/wording/{source_name(layer)}"
    try:
        document = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as error:
        raise configuration_refusal(
            f"ConfigurationMalformed: {source} is not valid TOML",
            str(error),
            f"correct the syntax in {source}, then run `{COMMAND}`",
        ) from None
    defect = _defect(document, SPEC[layer])
    if defect is not None:
        raise configuration_refusal(
            f"ConfigurationMalformed: {source} {defect}",
            "the domain code fills each sentence with exactly the placeholders listed for it in "
            "nwexpress.domain.wording_render, so a sentence that differs is read as a missing or misplaced word",
            f"correct {source} to the declared sections, keys and placeholders, then run `{COMMAND}`",
        )
    rendered = render_catalog_module(
        toml_text,
        source=source,
        regenerate=COMMAND,
        title=f"{layer} wording",
    )
    if isinstance(rendered, Refused):
        defect = rendered.defects[0]
        raise configuration_refusal(defect.what, defect.why, defect.how)
    return rendered.value


def _defect(document: dict, spec: MappingProxyType) -> str | None:
    """The first way the decoded source departs from the declared sections, keys and placeholders, or None."""
    declared: set[tuple[str, str]] = set()
    for section, table in document.items():
        if not isinstance(table, dict):
            return f"holds the top-level value {section!r}, which is not a table"
        declared.update((section, key) for key in table)
    undeclared = sorted(declared - set(spec))
    if undeclared:
        return f"declares {undeclared}, which the domain does not read"
    missing = sorted(set(spec) - declared)
    if missing:
        return f"lacks {missing}, which the domain reads"
    for (section, key), placeholders in spec.items():
        value = document[section][key]
        if not isinstance(value, str):
            return f"[{section}] {key} is not a string"
        if placeholders is LITERAL:
            continue
        fields = {field for _, field, _, _ in Formatter().parse(value) if field}
        if fields != set(placeholders):
            return f"[{section}] {key} uses {sorted(fields)}, but the domain fills {sorted(placeholders)}"
    return None

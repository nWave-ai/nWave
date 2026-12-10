"""The readable page of a Markdown brief: prose for text fences, a description above each Mermaid source.

The diagram rule is the caller's: ``describe(source, ordinal)`` admits one Mermaid block or refuses it, and each
admitted diagram carries its ``description.text`` and ``source``. The HTML tokens and blocks come from the markdown
HTML module of this package.
"""

from __future__ import annotations

import re
from dataclasses import replace
from functools import partial
from html import escape
from typing import TYPE_CHECKING

from nwcore.domain.documents import output_kind as document_kind
from nwcore.domain.documents import output_set as document_set
from nwcore.domain.documents.markdown_html import (
    HTML_TOKENS,
    html_code_block,
    html_line,
    html_page,
    html_paragraphs,
)
from nwcore.result.checks import checked, collect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.domain.documents.brand import Brand
_MERMAID_IN_TEXT = re.compile(
    r"^(?P<fence>`{3,})mermaid[ \t]*\n(?P<body>[\s\S]*?)^(?P=fence)[ \t]*$",
    re.MULTILINE,
)


def _readable_parts(match) -> list[tuple[str, str]]:
    """One markdown block as readable parts: a line, code, prose or a Mermaid source."""
    if match["fence"] is None:
        return [("line", match["line"])]
    info, content = match["info"].strip(), match["content"]
    if info == "mermaid":
        return [("mermaid", content.removesuffix("\n"))]
    if info != "text":
        return [("code", content)]
    parts, cursor = [], 0
    for found in _MERMAID_IN_TEXT.finditer(content):
        parts += [
            ("prose", content[cursor : found.start()]),
            ("mermaid", found["body"].removesuffix("\n")),
        ]
        cursor = found.end()
    return [*parts, ("prose", content[cursor:])]


def _diagram_html(diagram) -> str:
    return (
        "<p>" + escape(diagram.description.text, quote=True) + "</p>\n"
        "<details><summary>Diagram source</summary><pre><code>"
        + escape(diagram.source, quote=True)
        + "</code></pre></details>"
    )


def _readable_part_html(kind: str, text: str, diagrams) -> str:
    if kind == "line":
        return html_line(text)
    if kind == "code":
        return html_code_block(text)
    if kind == "prose":
        return html_paragraphs(text)
    return _diagram_html(next(diagrams))


def readable_defects(markdown: str, describe) -> Built[tuple[object, ...]] | Refused:
    """The one diagram rule of a readable brief: every Mermaid block must be described and
    within the node limit. Refused names each broken diagram by its ordinal in this brief."""
    blocks = [_readable_parts(match) for match in HTML_TOKENS.finditer(markdown)]
    sources = [text for parts in blocks for kind, text in parts if kind == "mermaid"]
    return collect(
        partial(describe, source, ordinal) for ordinal, source in enumerate(sources, 1)
    )


def _named_check(describe, path, markdown):
    described = readable_defects(markdown, describe)
    if isinstance(described, Refused):
        return checked(
            None,
            (replace(d, what=f"{path}: {d.what}") for d in described.defects),
        )
    return Built(None)


def briefs_gate(briefs, readable_language, describe):
    """Refused, naming each brief, when the readable rule is on and any brief breaks it.
    Every brief written while the setting is on is checked, whatever its kind or HTML setting."""
    if readable_language is None:
        return Built(None)
    return collect(
        partial(_named_check, describe, path, markdown) for path, markdown in briefs
    )


def readable_html(
    markdown: str, brand: Brand, language: str, describe
) -> Built[str] | Refused:
    """The readable page: prose for text fences, a description above each Mermaid source.

    Refuses, naming every broken diagram, when any Mermaid block breaks its rule; then no
    page is built.
    """
    blocks = [_readable_parts(match) for match in HTML_TOKENS.finditer(markdown)]
    described = readable_defects(markdown, describe)
    if isinstance(described, Refused):
        return described
    diagrams = iter(described.value)
    body = "\n".join(
        "\n".join(_readable_part_html(kind, text, diagrams) for kind, text in parts)
        for parts in blocks
    )
    return Built(html_page(brand, body, language))


def readable_gate(outputs: document_set.OutputSet, readable_language, describe):
    """Refused, naming each brief file, when the readable rule is on and a written brief breaks
    it. Every markdown brief of a command is checked, whatever its kind or HTML setting."""
    return briefs_gate(
        (
            (output.path, output.data.decode("utf-8"))
            for output in outputs.outputs
            if output.kind is document_kind.OutputKind.Markdown
        ),
        readable_language,
        describe,
    )

"""Markdown to HTML: the page of one markdown document, with headings, escaped paragraphs, code blocks and safe links."""

from __future__ import annotations

import re
from html import escape
from typing import TYPE_CHECKING

from nwcore.text.escaping import unescape


if TYPE_CHECKING:
    from nwcore.domain.documents.brand import Brand


HTML_TOKENS = re.compile(
    r"^(?P<fence>`{3,})(?P<info>[^`\n]*)\n(?P<content>[\s\S]*?)(?P=fence)$|^(?P<line>.*)$",
    re.MULTILINE,
)
_HTML_HEADING = re.compile(r"(#{1,6}) (.*)")


def html_paragraphs(content: str) -> str:
    """Readable form of a text fence: one escaped paragraph per non-blank line."""
    return "\n".join(
        "<p>" + escape(line, quote=True) + "</p>"
        for line in content.split("\n")
        if line.strip()
    )


_MARKDOWN_LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
_SAFE_LINK_TARGET = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_./-]*(#[A-Za-z0-9_.-]*)?")


def _anchor(match):
    """A link becomes an anchor only when its target is a relative path; otherwise it stays text."""
    if _SAFE_LINK_TARGET.fullmatch(match[2]) is None:
        return match[0]
    return f'<a href="{match[2]}">{match[1]}</a>'


def html_code_block(content: str) -> str:
    return "<pre><code>" + escape(content, quote=True) + "</code></pre>"


def html_line(line: str, *, links: bool = False) -> str:
    heading = _HTML_HEADING.fullmatch(line) if line.startswith("#") else None
    if heading:
        level = len(heading[1])
        return f"<h{level}>{escape(unescape(heading[2]), quote=True)}</h{level}>"
    if not line:
        return ""
    text = escape(unescape(line), quote=True)
    return "<p>" + (_MARKDOWN_LINK.sub(_anchor, text) if links else text) + "</p>"


def html_page(brand: Brand, body: str, language: str | None = None) -> str:
    html_open = (
        "<html>"
        if language is None
        else f'<html lang="{escape(language, quote=True)}">'
    )
    return (
        "<!doctype html>\n"
        + html_open
        + '<head><meta charset="utf-8"><style>'
        + brand.css
        + "</style></head><body>"
        + brand.logo.decode("utf-8")
        + "\n"
        + body
        + "\n</body></html>\n"
    )


def render_html(markdown: str, brand: Brand, *, links: bool = False) -> str:
    def block(match):
        if match["fence"] is not None:
            return html_code_block(match["content"])
        return html_line(match["line"], links=links)

    return html_page(brand, "\n".join(map(block, HTML_TOKENS.finditer(markdown))))

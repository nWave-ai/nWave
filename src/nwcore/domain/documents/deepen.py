"""Shift each heading of a Markdown text one level down, leaving fenced code as it is."""

from __future__ import annotations

import re

from nwcore.domain.documents.markdown_html import HTML_TOKENS


def deepen(markdown):
    tokens = HTML_TOKENS.finditer(markdown)
    return "\n".join(
        match[0]
        if match["fence"] is not None
        else "#" + match[0]
        if match[0].startswith("#") and re.match(r"#{1,5} ", match[0])
        else match[0]
        for match in tokens
    )

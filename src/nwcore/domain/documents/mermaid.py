"""Mermaid blocks: the diagram type a block declares and the distinct nodes of a supported diagram.

The node count is a tokenizer over the common syntax of each supported type, not a Mermaid parser: exotic syntax can
miscount, and the brief states that as a limit. A block of an unsupported type has no measured node count (None).
"""

from __future__ import annotations

import re


_FLOWCHART = frozenset({"flowchart", "graph"})
_C4 = frozenset({"C4Context", "C4Container", "C4Component"})
_SEQUENCE = frozenset({"sequenceDiagram"})
_FLOW_KEYWORDS = (
    "subgraph",
    "classDef",
    "class ",
    "style ",
    "linkStyle",
    "click ",
    "direction ",
    "accTitle",
    "accDescr",
)
_QUOTED = re.compile(r'"[^"]*"')
_BRACKETED = re.compile(r"\[[^\[\]]*\]|\([^()]*\)|\{[^{}]*\}|\|[^|]*\|")
_EDGE_TEXT = re.compile(r"--\s+[^-\n]+?\s+(?:-{2,}|={2,})>?")
_EDGE = re.compile(r"<?(?:-{2,}|={2,}|-\.+-?)(?:[ox](?![A-Za-z0-9_]))?>?")
_IDENTIFIER = re.compile(r"[A-Za-z0-9_]+")
_C4_ELEMENT = re.compile(
    r"\s*((?:Person|System|Container|Component)\w*)\(\s*([A-Za-z0-9_]+)\s*,"
)
_PARTICIPANT = re.compile(r"\s*(?:participant|actor)\s+([A-Za-z0-9_]+)")
_MESSAGE = re.compile(
    r"\s*([A-Za-z0-9_]+)\s*--?(?:>>?|[x)])[+-]?\s*([A-Za-z0-9_]+)\s*:"
)


def diagram_kind(source: str) -> str:
    """The Mermaid type a block declares: its first word outside comment lines; "" for an empty block."""
    return _header_and_body(source)[0]


def count_nodes(source: str) -> int | None:
    """The number of distinct nodes of a supported diagram; None for an unmeasured type."""
    kind, body = _header_and_body(source)
    if kind in _FLOWCHART:
        return len(_flowchart_nodes(body))
    if kind in _C4:
        return len(_c4_nodes(body))
    if kind in _SEQUENCE:
        return len(_sequence_nodes(body))
    return None


def _header_and_body(source: str) -> tuple[str, list[str]]:
    lines = [
        line.strip()
        for line in source.split("\n")
        if line.strip() and not line.strip().startswith("%%")
    ]
    if not lines:
        return "", []
    header, *inline = _statements(lines[0])
    words = header.split()
    kind = words[0] if words else lines[0].split()[0]
    return kind, [part for part in inline if part] + lines[1:]


def _statements(line: str) -> list[str]:
    """The stripped pieces of one line, split at each ';' outside a quoted label, a bracketed text and an edge label
    between pipes. Each such ';' is label text, not the end of a statement."""
    pieces: list[str] = []
    current: list[str] = []
    depth = 0
    piped = False
    quoted = False
    for char in line:
        if char == '"':
            quoted = not quoted
        elif not quoted:
            if char in "[({":
                depth += 1
            elif char in "])}":
                depth = max(depth - 1, 0)
            elif char == "|":
                piped = not piped
            elif char == ";" and not (depth or piped):
                pieces.append("".join(current))
                current = []
                continue
        current.append(char)
    pieces.append("".join(current))
    return [piece.strip() for piece in pieces]


def _flowchart_nodes(lines: list[str]) -> set[str]:
    names: set[str] = set()
    for line in lines:
        if line == "end" or line.startswith(_FLOW_KEYWORDS):
            continue
        names.update(_IDENTIFIER.findall(_without_edges_and_labels(line)))
    return names


def _without_edges_and_labels(line: str) -> str:
    text = _QUOTED.sub(" ", line)
    while (stripped := _BRACKETED.sub(" ", text)) != text:
        text = stripped
    return _EDGE.sub(" ", _EDGE_TEXT.sub(" ", text))


def _c4_nodes(lines: list[str]) -> set[str]:
    return {
        match[2]
        for line in lines
        if (match := _C4_ELEMENT.match(line)) and "Boundary" not in match[1]
    }


def _sequence_nodes(lines: list[str]) -> set[str]:
    names: set[str] = set()
    for line in lines:
        if participant := _PARTICIPANT.match(line):
            names.add(participant[1])
        if message := _MESSAGE.match(line):
            names.update((message[1], message[2]))
    return names

"""The request-pieces kind: the sentence pieces of a request, in order, read line by line.

A heading line (one whose first non-blank character is a hash) is skipped. Each other line is cut after a terminal mark (dot,
question or exclamation) followed by white space, and each piece is stripped; a line with no mark is one piece. Empty pieces
are dropped. The split is per line, so a line break without a mark ends a piece, as the request reader has always done.
The spec carries no argument; the text is the subject.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.total_entry import total_entry


_BOUNDARY = re.compile(r"(?<=[.?!])\s+")


@dataclass(frozen=True)
class RequestPiecesSpec:
    """The split rule is fixed by the kind; the spec carries no argument."""


@total_entry("request_pieces", "decide_request_pieces")
def decide_request_pieces(
    spec: object, text: object
) -> Decision[tuple[str, ...]] | Finding:
    if type(spec) is not RequestPiecesSpec:
        return Finding("request_pieces", "spec", "not a request pieces spec")
    if type(text) is not str:
        return Finding("request_pieces", "text", "not text")
    pieces: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        pieces += [piece.strip() for piece in _BOUNDARY.split(line)]
    return Decision(tuple(piece for piece in pieces if piece))

"""The edge-matrix kind: every interface crossed with every category needs one cell, and no other cell is accepted.

The interfaces are the interface lines as written; each must open with an id. The cells are given per matrix line in order as
(identifier, parsed): the id the line opens with, and whether the caller's cell grammar parsed it. The first defect decides:
an interface with no id, a malformed cell, a cell naming no interface and category pair, or the pairs no cell covers. The
categories are the spec's argument. The decision is (code, subject, missing) with the module codes below; subject is None when
it does not apply, and missing lists the pairs a refusal names as missing.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.kinds.prefixed_item import PrefixedItem


OK = "ok"
NO_ID = "no_id"
MALFORMED = "malformed"
UNKNOWN_PAIR = "unknown_pair"
MISSING_PAIRS = "missing_pairs"


@dataclass(frozen=True)
class EdgeMatrixSpec:
    categories: tuple


def _text_all(values: object) -> bool:
    return type(values) is tuple and all(type(value) is str for value in values)


def _cell_ok(cell: object) -> bool:
    if type(cell) is not tuple:
        return False
    try:
        identifier, parsed = cell
    except ValueError:
        return False
    return (identifier is None or type(identifier) is str) and type(parsed) is bool


def _cells_ok(values: object) -> bool:
    return type(values) is tuple and all(_cell_ok(cell) for cell in values)


@total_entry("edge_matrix", "decide_edge_matrix")
def decide_edge_matrix(
    spec: object, interfaces: object, cells: object
) -> Decision[tuple] | Finding:
    if type(spec) is not EdgeMatrixSpec or not _text_all(spec.categories):
        return Finding("edge_matrix", "spec", "not an edge matrix spec")
    if not _text_all(interfaces) or not _cells_ok(cells):
        return Finding("edge_matrix", "arguments", "not text or cells")
    identifiers: list[str] = []
    for interface in interfaces:
        identifier = PrefixedItem(interface).identifier
        if identifier is None:
            return Decision((NO_ID, interface, ()))
        identifiers.append(identifier)
    pairs = tuple(
        f"{identifier}.{category}"
        for identifier in identifiers
        for category in spec.categories
    )
    covered: list[str] = []
    for position, (identifier, parsed) in enumerate(cells):
        if not parsed:
            named = (identifier,) if identifier in pairs else ()
            return Decision((MALFORMED, str(position), named))
        if identifier not in pairs:
            return Decision((UNKNOWN_PAIR, str(position), ()))
        covered.append(identifier)
    missing = tuple(pair for pair in pairs if pair not in covered)
    if missing:
        return Decision((MISSING_PAIRS, None, missing))
    return Decision((OK, None, ()))

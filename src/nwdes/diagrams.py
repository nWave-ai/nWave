"""Mermaid diagrams on the readable page: the author's description and the node limit.

A diagram reaches the readable page only when its block declares exactly one non-empty
description, as a `%% alt:` line, and names at most NODE_LIMIT distinct nodes of a supported
type. The node count is measured by nwcore.domain.documents.mermaid; this module owns the
description rule, the limit and the refusal wording.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from nwcore.domain.documents.mermaid import count_nodes, diagram_kind
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


# Provisional limit decided by Ale on 11 Nov 2026. Change it here and nowhere else.
NODE_LIMIT = 25

_DESCRIPTION_LINE = re.compile(r"^[ \t]*%%[ \t]*alt:(.*)$", re.MULTILINE)


@dataclass(frozen=True)
class Description:
    """The author's one sentence about a diagram; never empty."""

    text: str

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError(
                "a diagram description is never empty: build it from the author's %% alt: line"
            )


@dataclass(frozen=True)
class Diagram:
    """A diagram admitted to the readable page: its description and its Mermaid source."""

    description: Description
    source: str


def describe(source: str, ordinal: int) -> Built[Diagram] | Refused:
    """Admit one Mermaid block, or refuse it with every rule it breaks; `ordinal` numbers it."""
    lines = _DESCRIPTION_LINE.findall(source)
    nodes = count_nodes(source)
    defects = list(_description_defects(lines, ordinal))
    if nodes is None:
        defects.append(_unmeasured_defect(source, ordinal))
    elif nodes > NODE_LIMIT:
        defects.append(_limit_defect(nodes, ordinal))
    if defects:
        return checked(None, defects)
    return Built(Diagram(Description(lines[0].strip()), source))


def _description_defects(lines: list[str], ordinal: int) -> tuple[Defect, ...]:
    how = (
        "Keep exactly one line `%% alt: <one sentence saying what the diagram shows>` "
        "inside its mermaid block, then rerun the same document command."
    )
    if not lines:
        return (
            Defect(
                f"Mermaid diagram {ordinal} has no description",
                "The readable page shows a description as text in place of the diagram; "
                "without one a reader gets only the code.",
                how,
            ),
        )
    if len(lines) > 1:
        return (
            Defect(
                f"Mermaid diagram {ordinal} declares {len(lines)} descriptions",
                "A diagram has one description; a second one would be ambiguous.",
                how,
            ),
        )
    if not lines[0].strip():
        return (
            Defect(
                f"Mermaid diagram {ordinal} has an empty description",
                "An empty description would show an empty paragraph in place of the diagram.",
                how,
            ),
        )
    return ()


def _unmeasured_defect(source: str, ordinal: int) -> Defect:
    kind = diagram_kind(source) or "empty"
    return Defect(
        f"Mermaid diagram {ordinal} is of type {kind}, whose node count is not measured",
        "The 25-node limit cannot be checked for this diagram type.",
        "Express it as a flowchart, a C4Context, C4Container or C4Component diagram, or a "
        f"sequenceDiagram of at most {NODE_LIMIT} distinct nodes, then rerun the same "
        "document command.",
    )


def _limit_defect(nodes: int, ordinal: int) -> Defect:
    return Defect(
        f"Mermaid diagram {ordinal} has {nodes} distinct nodes, above the limit of {NODE_LIMIT}",
        f"A readable diagram must stay small enough to follow as text; the limit is "
        f"{NODE_LIMIT} distinct nodes.",
        f"Split the diagram into diagrams of at most {NODE_LIMIT} distinct nodes, each with "
        "its own `%% alt:` line, then rerun the same document command.",
    )

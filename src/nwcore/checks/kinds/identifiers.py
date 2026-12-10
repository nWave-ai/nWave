"""The identifiers kind: the identifier-shaped words a text holds, as a set.

An identifier is a word that does not start with a digit: the matches of the identifier pattern, a pattern scan with result
matches. The text is the subject; the spec carries no argument.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.scan import ScanSpec, decide_scan
from nwcore.checks.kinds.total_entry import total_entry


if TYPE_CHECKING:
    from nwcore.checks.kinds.decision import Decision


_IDENTIFIER = r"[^\W\d]\w*"


@dataclass(frozen=True)
class IdentifierSpec:
    """The identifier pattern is fixed by the kind; the spec carries no argument."""


@total_entry("identifiers", "decide_identifiers")
def decide_identifiers(
    spec: object, text: object
) -> Decision[frozenset[str]] | Finding:
    if type(spec) is not IdentifierSpec:
        return Finding("identifiers", "spec", "not an identifier spec")
    if type(text) is not str:
        return Finding("identifiers", "text", "not text")
    scan = ScanSpec.build((_IDENTIFIER,), "pattern", "matches")
    if isinstance(scan, Finding):
        return scan
    return decide_scan(scan, text)

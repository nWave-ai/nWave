"""The locator kind: the first citation PATH:LINE in an evidence text, decided as its path and its line number.

A path is letters, digits, underscores, dots, slashes and hyphens followed by one dot and an extension; the line is a run of
digits. The decision is the pair (path, line) of the first citation, or a Finding when the text holds none or is not text.
A line too long for an integer is a Finding through the entry boundary, never an exception.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.total_entry import total_entry


_PATH = r"[A-Za-z0-9_./-]+"
_EXTENSION = r"\.[A-Za-z0-9]+"
_LINE = r"\d+"
_CITATION = re.compile(f"(?P<path>{_PATH}{_EXTENSION}):(?P<line>{_LINE})")


@dataclass(frozen=True)
class LocatorSpec:
    """The citation form is fixed by the kind; the spec carries no argument."""


@total_entry("locator", "decide_locator")
def decide_locator(spec: object, text: object) -> Decision[tuple[str, int]] | Finding:
    if type(spec) is not LocatorSpec:
        return Finding("locator", "spec", "not a locator spec")
    if type(text) is not str:
        return Finding("locator", "text", "not text")
    match = _CITATION.search(text)
    if match is None:
        return Finding("locator", "text", "no PATH:LINE citation")
    return Decision((match.group("path"), int(match.group("line"))))

"""The conflict-lines kind: every request sentence has one conflict line; a malformed or unknown line is named with the rest.

The caller parses each conflict line with its own grammar and passes, per line in order, the sentence id it opens with, or
None when the line is malformed. The kind decides the rest: a line that is malformed or opens with no sentence id of the
request is rejected, and each sentence with no accepted line is uncovered. The sentence ids are the spec's argument. The
decision is a tuple (refused, rejected, uncovered); rejected holds (position, code) with the module codes MALFORMED and UNKNOWN.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.total_entry import total_entry


MALFORMED = "malformed"
UNKNOWN = "unknown"


@dataclass(frozen=True)
class ConflictSpec:
    sentence_ids: tuple


def _identifiers(values: object) -> bool:
    return type(values) is tuple and all(
        value is None or type(value) is str for value in values
    )


@total_entry("conflict_lines", "decide_conflict_lines")
def decide_conflict_lines(spec: object, lines: object) -> Decision[tuple] | Finding:
    if type(spec) is not ConflictSpec or type(spec.sentence_ids) is not tuple:
        return Finding("conflict_lines", "spec", "not a conflict spec")
    if not all(type(value) is str for value in spec.sentence_ids):
        return Finding("conflict_lines", "spec", "not a tuple of text")
    if not _identifiers(lines):
        return Finding("conflict_lines", "lines", "not a tuple of ids")
    rejected: list[tuple] = []
    covered: set[str] = set()
    for position, identifier in enumerate(lines):
        if identifier is None:
            rejected.append((position, MALFORMED))
        elif identifier not in spec.sentence_ids:
            rejected.append((position, UNKNOWN))
        else:
            covered.add(identifier)
    uncovered = tuple(
        sentence for sentence in spec.sentence_ids if sentence not in covered
    )
    refused = bool(rejected or uncovered)
    return Decision((refused, tuple(rejected), uncovered))

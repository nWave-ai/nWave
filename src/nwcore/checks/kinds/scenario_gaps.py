"""The scenario-gap kind: every promise a request sentence maps to has at least one scenario; each gap is named once.

The items are the sentence-map lines as written. A line whose body is not-testable maps no promise; any other line maps the
comma-separated promise names of its body. A (sentence, promise) pair is a gap when the promise is not among the covered
promises (the spec's arguments). The decision is a tuple of gaps, in the order the sentence map gives them, each pair once.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.kinds.prefixed_item import PrefixedItem


@dataclass(frozen=True)
class ScenarioGapSpec:
    not_testable: str
    covered: tuple


def _all_text(values: object) -> bool:
    return type(values) is tuple and all(type(value) is str for value in values)


@total_entry("scenario_gaps", "decide_scenario_gaps")
def decide_scenario_gaps(spec: object, items: object) -> Decision[tuple] | Finding:
    if type(spec) is not ScenarioGapSpec or not _all_text(spec.covered):
        return Finding("scenario_gaps", "spec", "not a scenario gap spec")
    if type(spec.not_testable) is not str or not _all_text(items):
        return Finding("scenario_gaps", "items", "not a tuple of text")
    gaps: list[tuple[str, str]] = []
    for item in items:
        sentence = PrefixedItem(item).identifier
        _head, _separator, body = item.partition("=>")
        body = body.strip()
        if sentence is None or body.startswith(spec.not_testable):
            continue
        for promise in (name.strip() for name in body.split(",")):
            if promise not in spec.covered and (sentence, promise) not in gaps:
                gaps.append((sentence, promise))
    return Decision(tuple(gaps))

"""The presence kind: a decided field is required when its decision is yes, and refused when a decision other than yes gives it.

The decision is the value the journal holds for the deciding field, or None when no value is recorded (an undecided or an
absent decision): None checks nothing. Only the exact text yes is yes; any other value is not yes. The given flag says
whether the field is present; an empty value is present, as the record counts a key that is present.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry


REQUIRED = "required"
FORBIDDEN = "forbidden"
UNCHECKED = "unchecked"


@dataclass(frozen=True)
class PresenceSpec:
    name: str

    def __post_init__(self) -> None:
        refused = _refusal(self.name)
        if refused is not None:
            raise ValueError(f"{refused.subject}: {refused.details}")

    @classmethod
    @total_entry("presence", "PresenceSpec.build")
    def build(cls, name: object) -> PresenceSpec | Finding:
        refused = _refusal(name)
        if refused is not None:
            return refused
        return cls(name)


@total_entry("presence", "decide_presence")
def decide_presence(
    spec: PresenceSpec, decision: object, given: object
) -> Decision | Finding:
    if type(spec) is not PresenceSpec:
        return Finding("presence", "spec", "not a presence spec")
    if type(given) is not bool:
        return Finding("presence", "given", "not a flag")
    if decision is None:
        return Decision(UNCHECKED)
    if type(decision) is str and decision == "yes":
        if given:
            return Decision(REQUIRED)
        return Finding("presence", diagnostic_subject(spec.name), "missing")
    if given:
        return Finding("presence", diagnostic_subject(spec.name), "value")
    return Decision(FORBIDDEN)


def _refusal(name: object) -> Finding | None:
    if type(name) is not str or not name.strip():
        return Finding("presence", "name", "not a field name")
    return None

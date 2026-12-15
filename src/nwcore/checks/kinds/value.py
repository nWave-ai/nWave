"""The value kind: a declared value decided by the nwcore.kinds rule of its kind. No rule is restated here.

prefix_ids and ids exist because nwcore.kinds reads a field through the KindSpec protocol, which names them; the value
kinds declared here never read them, and they keep their defaults.

Every construction path runs the same validator: build returns its refusal as a Finding for caller input, and direct
construction raises ValueError, because a spec built by hand with an unknown kind is a programming error.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.kinds.boolean_value import accept_boolean
from nwcore.kinds.choice_value import accept_choice
from nwcore.kinds.evidence_length import accept_evidence
from nwcore.kinds.field_refusal import FieldRefusal
from nwcore.kinds.integer_value import accept_integer
from nwcore.kinds.text_value import accept_text


KINDS = ("text", "integer", "boolean", "choice", "evidence")


@dataclass(frozen=True)
class ValueSpec:
    name: str
    kind: str
    min_chars: int = 0
    choices: tuple[str, ...] = ()
    evidence_chars: int | None = None
    prefix_ids: bool = False
    ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        refused = _refusal(
            self.name, self.kind, self.min_chars, self.choices, self.evidence_chars
        )
        if refused is not None:
            raise ValueError(f"{refused.subject}: {refused.details}")

    @classmethod
    @total_entry("value", "ValueSpec.build")
    def build(
        cls,
        name: object,
        kind: object,
        min_chars: object = 0,
        choices: object = (),
        evidence_chars: object = None,
    ) -> ValueSpec | Finding:
        refused = _refusal(name, kind, min_chars, choices, evidence_chars)
        if refused is not None:
            return refused
        return cls(name, kind, min_chars, choices, evidence_chars)


@total_entry("value", "decide_value")
def decide_value(spec: ValueSpec, raw: str) -> Decision | Finding:
    if type(spec) is not ValueSpec:
        return Finding("value", "spec", "not a value spec")
    if type(raw) is not str:
        return Finding("value", "raw", "not text")
    outcome = _accept(spec, raw)
    if isinstance(outcome, FieldRefusal):
        return Finding("value", diagnostic_subject(spec.name), outcome.reason.value)
    return Decision(outcome)


def _refusal(
    name: object,
    kind: object,
    min_chars: object,
    choices: object,
    evidence_chars: object,
) -> Finding | None:
    if type(name) is not str or not name.split():
        return Finding("value", "name", "a field needs a name")
    if type(kind) is not str or kind not in KINDS:
        return Finding("value", diagnostic_subject(kind), "kind: " + ", ".join(KINDS))
    if type(min_chars) is not int or min_chars < 0:
        return Finding("value", diagnostic_subject(name), "min_chars is not a count")
    if type(choices) is not tuple or not all(type(choice) is str for choice in choices):
        return Finding("value", diagnostic_subject(name), "choices is not text")
    if evidence_chars is not None and (
        type(evidence_chars) is not int or evidence_chars < 0
    ):
        return Finding("value", diagnostic_subject(name), "evidence is not a count")
    return None


def _accept(spec: ValueSpec, raw: str) -> object:
    if spec.kind == "text":
        return accept_text(spec, raw)
    if spec.kind == "integer":
        return accept_integer(spec, raw)
    if spec.kind == "boolean":
        return accept_boolean(spec, raw)
    if spec.kind == "choice":
        return accept_choice(spec, raw)
    return accept_evidence(spec, raw)

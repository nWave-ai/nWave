"""The named-trigger kind: whether a reason names one trigger word as a whole word, the reason lowered first as it is read.

The word is the spec's argument. The reason is the subject, lowered before the whole-word search.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.scan import ScanSpec, decide_scan
from nwcore.checks.kinds.total_entry import total_entry


@dataclass(frozen=True)
class NamedTriggerSpec:
    word: str


@total_entry("named_trigger", "decide_named_trigger")
def decide_named_trigger(spec: object, reason: object) -> Decision[bool] | Finding:
    if type(spec) is not NamedTriggerSpec or type(spec.word) is not str:
        return Finding("named_trigger", "spec", "not a named trigger spec")
    if type(reason) is not str:
        return Finding("named_trigger", "reason", "not text")
    scan = ScanSpec.build((spec.word,), "word", "found")
    if isinstance(scan, Finding):
        return scan
    outcome = decide_scan(scan, reason.lower())
    return Decision(isinstance(outcome, Decision) and spec.word in outcome.value)

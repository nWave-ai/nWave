"""The trigger-words kind: which words of a declared list occur in a text as whole words, the case of the text kept as written.

The word list is the spec's argument: the kind holds no list. Occurrence is the word-mode scan with result found.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.scan import ScanSpec, decide_scan
from nwcore.checks.kinds.total_entry import total_entry


if TYPE_CHECKING:
    from nwcore.checks.kinds.decision import Decision


@dataclass(frozen=True)
class TriggerSpec:
    words: tuple


@total_entry("trigger_words", "decide_trigger_words")
def decide_trigger_words(
    spec: object, text: object
) -> Decision[frozenset[str]] | Finding:
    if type(spec) is not TriggerSpec:
        return Finding("trigger_words", "spec", "not a trigger spec")
    if type(text) is not str:
        return Finding("trigger_words", "text", "not text")
    scan = ScanSpec.build(spec.words, "word", "found")
    if isinstance(scan, Finding):
        return scan
    return decide_scan(scan, text)

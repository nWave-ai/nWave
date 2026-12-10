"""The symbol-mention kind: whether a dotted symbol occurs in a text as whole words.

A dotted symbol is found when each of its non-empty dotted parts occurs as a whole word: a word-mode scan over the parts with
result all. A symbol with no non-empty part is a Finding, not a mention. The symbol is the spec; the text is the subject.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.scan import ScanSpec, decide_scan
from nwcore.checks.kinds.total_entry import total_entry


@dataclass(frozen=True)
class SymbolSpec:
    symbol: str


@total_entry("symbol_mention", "decide_symbol_mention")
def decide_symbol_mention(spec: object, text: object) -> Decision[bool] | Finding:
    if type(spec) is not SymbolSpec or type(spec.symbol) is not str:
        return Finding("symbol_mention", "spec", "not a symbol spec")
    if type(text) is not str:
        return Finding("symbol_mention", "text", "not text")
    parts = tuple(part for part in spec.symbol.split(".") if part)
    if not parts:
        return Finding("symbol_mention", "symbol", "no dotted part")
    scan = ScanSpec.build(parts, "word", "all")
    if isinstance(scan, Finding):
        return scan
    return Decision(isinstance(decide_scan(scan, text), Decision))

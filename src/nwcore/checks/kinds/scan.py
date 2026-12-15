"""The scan kind: tokens, names or patterns searched in a text under a match mode, decided under a result mode.

Match modes: word (a whole word, case as written), folded_word (a whole word in the lowered text), name (a boundary only
on a side where the name edges with a word character) and pattern (each token is a regular expression). Result modes:
all (every token found), any (one token found), found (the set of tokens found), matches (every matched text) and first
(the first matched text). A token mode returns the token itself as the matched text.

Every construction path runs the same validator: build returns its refusal as a Finding for caller input, and direct
construction raises ValueError, because an invalid spec built by hand is a programming error. So decide_scan only ever
receives a valid ScanSpec and returns a Decision or a Finding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.total_entry import total_entry


MATCH_MODES = ("word", "folded_word", "name", "pattern")
RESULT_MODES = ("all", "any", "found", "matches", "first")


@dataclass(frozen=True)
class ScanSpec:
    tokens: tuple[str, ...]
    match: str
    result: str

    def __post_init__(self) -> None:
        refused = _refusal(self.tokens, self.match, self.result)
        if refused is not None:
            raise ValueError(f"{refused.subject}: {refused.details}")

    @classmethod
    @total_entry("scan", "ScanSpec.build")
    def build(cls, tokens: object, match: object, result: object) -> ScanSpec | Finding:
        refused = _refusal(tokens, match, result)
        if refused is not None:
            return refused
        return cls(tokens, match, result)


@total_entry("scan", "decide_scan")
def decide_scan(spec: ScanSpec, text: str) -> Decision | Finding:
    if type(spec) is not ScanSpec:
        return Finding("scan", "spec", "not a scan spec")
    if type(text) is not str:
        return Finding("scan", "text", "not text")
    try:
        return _decide(spec, text)
    except (re.error, RecursionError, OverflowError):
        return Finding("scan", "pattern", "match failed")


def _decide(spec: ScanSpec, text: str) -> Decision | Finding:
    if spec.result == "matches":
        return Decision(
            frozenset(
                matched
                for token in spec.tokens
                for matched in _matched_texts(spec, token, text)
            )
        )
    if spec.result == "first":
        return _first(spec, text)
    found = frozenset(
        token for token in spec.tokens if _matched_texts(spec, token, text)
    )
    if spec.result == "found":
        return Decision(found)
    if spec.result == "any":
        return Decision(found) if found else Finding("scan", "tokens", "none found")
    return _all(spec, found)


def _refusal(tokens: object, match: object, result: object) -> Finding | None:
    if type(tokens) is not tuple or not all(type(token) is str for token in tokens):
        return Finding("scan", "tokens", "not a tuple of text")
    if type(match) is not str or match not in MATCH_MODES:
        return Finding(
            "scan", diagnostic_subject(match), "match mode: " + ", ".join(MATCH_MODES)
        )
    if type(result) is not str or result not in RESULT_MODES:
        return Finding(
            "scan",
            diagnostic_subject(result),
            "result mode: " + ", ".join(RESULT_MODES),
        )
    if match == "pattern":
        for token in tokens:
            try:
                re.compile(token)
            except (re.error, RecursionError, OverflowError):
                return Finding(
                    "scan", diagnostic_subject(token), "not a regular expression"
                )
    return None


def _all(spec: ScanSpec, found: frozenset[str]) -> Decision | Finding:
    if not spec.tokens:
        return Finding("scan", "tokens", "none given")
    for token in spec.tokens:
        if token not in found:
            return Finding("scan", diagnostic_subject(token), "absent")
    return Decision(found)


def _first(spec: ScanSpec, text: str) -> Decision | Finding:
    for token in spec.tokens:
        matched = _matched_texts(spec, token, text)
        if matched:
            return Decision(matched[0])
    return Finding("scan", "tokens", "no token found")


def _matched_texts(spec: ScanSpec, token: str, text: str) -> list[str]:
    if spec.match == "pattern":
        return [matched.group(0) for matched in re.finditer(token, text)]
    return [token] if _search(spec.match, token, text) is not None else []


def _search(mode: str, token: str, text: str) -> re.Match[str] | None:
    if mode == "name":
        return re.search(_name_pattern(token), text)
    subject = text.lower() if mode == "folded_word" else text
    return re.search(_word_pattern(token), subject)


def _word_pattern(token: str) -> str:
    return rf"(?<!\w){re.escape(token)}(?!\w)"


def _name_pattern(name: str) -> str:
    lead = r"(?<!\w)" if re.match(r"\w", name) else ""
    trail = r"(?!\w)" if re.search(r"\w\Z", name) else ""
    return lead + re.escape(name) + trail

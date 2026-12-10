"""The sentence-map kind: every request sentence is mapped to promises that exist, or declared not testable with a reason.

Each item is a sentence-map line as written. It must open with a sentence id of the request; then it names promise ids
separated by commas, or it declares the sentence not testable with a reason of at least the minimum length. The sentence
ids, the promise ids, the not-testable marker and the minimum length are the spec's arguments.

The decision is a tuple (refused, problems, rejected, uncovered). problems holds (item, identifier, code, detail) for each
line that fails. The codes are the module constants below; a detail that does not apply is None. uncovered holds the
sentence ids that no accepted line maps. A line that fails is rejected and does not cover its sentence.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.kinds.prefixed_item import PrefixedItem


NOT_SENTENCE = "not_sentence"
NO_ARROW = "no_arrow"
SHORT_REASON = "short_reason"
EMPTY_NAME = "empty_name"
UNKNOWN_PROMISE = "unknown_promise"


@dataclass(frozen=True)
class SentenceMapSpec:
    sentence_ids: tuple
    promise_ids: tuple
    not_testable: str
    min_reason: int


def _all_text(values: object) -> bool:
    return type(values) is tuple and all(type(value) is str for value in values)


def _problem(body: str, spec: SentenceMapSpec) -> tuple | None:
    text = body.strip()
    if text.startswith(spec.not_testable):
        reason = text[len(spec.not_testable) :].strip()
        return None if len(reason) >= spec.min_reason else (SHORT_REASON, None)
    names = [name.strip() for name in text.split(",")]
    if not all(names):
        return EMPTY_NAME, None
    unknown = [name for name in names if name not in spec.promise_ids]
    if unknown:
        return UNKNOWN_PROMISE, ", ".join(unknown)
    return None


def _spec_ok(spec: object) -> bool:
    return (
        type(spec) is SentenceMapSpec
        and _all_text(spec.sentence_ids)
        and _all_text(spec.promise_ids)
        and type(spec.not_testable) is str
        and type(spec.min_reason) is int
    )


@total_entry("sentence_map", "decide_sentence_map")
def decide_sentence_map(spec: object, items: object) -> Decision[tuple] | Finding:
    if not _spec_ok(spec):
        return Finding("sentence_map", "spec", "not a sentence map spec")
    if not _all_text(items):
        return Finding("sentence_map", "items", "not a tuple of text")
    problems: list[tuple] = []
    rejected: list[str] = []
    covered: set[str] = set()
    for item in items:
        identifier = PrefixedItem(item).identifier
        head, separator, body = item.partition("=>")
        if (
            identifier is None
            or head.strip() != identifier
            or identifier not in spec.sentence_ids
        ):
            problems.append((item, None, NOT_SENTENCE, None))
            rejected.append(item)
            continue
        found = _problem(body, spec) if separator else (NO_ARROW, None)
        if found is not None:
            problems.append((item, identifier, found[0], found[1]))
            rejected.append(item)
            continue
        covered.add(identifier)
    uncovered = tuple(
        sentence for sentence in spec.sentence_ids if sentence not in covered
    )
    refused = bool(problems or uncovered)
    return Decision((refused, tuple(problems), tuple(rejected), uncovered))

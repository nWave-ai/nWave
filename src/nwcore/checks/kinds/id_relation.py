"""The identifier relation kind: covers, needs_ids, fixed_ids and cross, decided over the item texts of one field.

- covers: the items open with every required id; with prefix ids every item opens with one.
- needs_ids: every item is a case line 'ID | ARGV | EXPECT', and the case ids cover every required id.
- fixed_ids: the items open with every fixed id; each answer for a fixed id is a verdict
  ('pass - evidence', 'fixed:evidence' or 'n/a:reason'), and with evidence_chars its evidence has at least that many characters.
- cross: every interface has an id; every item is a matrix cell 'I1.cat => case => expected' or 'I1.cat => n/a: reason';
  every interface and category pair is covered.

The required ids are values the caller reads from the referenced field, so the kind never reads a reference itself.
Restated grammars: the case line, the matrix cell and the verdict are parsed here by private functions that mirror the
nwexpress owners (CaseSpec, CaseExpectation, MatrixCell, SelfReviewVerdict), because nwcore cannot import nwexpress.
The equivalence tests pin each restated rule to its owner.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass

from nwcore.checks.finding import Finding
from nwcore.checks.kinds.decision import Decision
from nwcore.checks.kinds.diagnostic_subject import diagnostic_subject
from nwcore.checks.kinds.id_set import decide_id_set, is_text_list
from nwcore.checks.kinds.total_entry import total_entry
from nwcore.kinds.identifier_coverage import missing_identifiers
from nwcore.kinds.prefixed_item import PrefixedItem


RELATIONS = ("covers", "needs_ids", "fixed_ids", "cross")
MIN_REASON = 15
EXPECTATION_KEYS = (
    "exit",
    "kind",
    "contains",
    "absent",
    "baseline-contains",
    "protects",
    "artifact",
)
EXPECTATION_KEY = re.compile("," + "(" + "|".join(EXPECTATION_KEYS) + ")=")
EXPECTATION_KINDS = ("new", "preserve")


@dataclass(frozen=True)
class IdRelationSpec:
    relation: str
    prefix_ids: bool
    required: tuple[str, ...] = ()
    interfaces: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    evidence_chars: int | None = None

    def __post_init__(self) -> None:
        refused = _refusal(
            self.relation,
            self.prefix_ids,
            self.required,
            self.interfaces,
            self.categories,
            self.evidence_chars,
        )
        if refused is not None:
            raise ValueError(f"{refused.subject}: {refused.details}")

    @classmethod
    @total_entry("id_relation", "IdRelationSpec.build")
    def build(  # noqa: PLR0913, PLR0917
        cls,
        relation: object,
        prefix_ids: object,
        required: object = (),
        interfaces: object = (),
        categories: object = (),
        evidence_chars: object = None,
    ) -> IdRelationSpec | Finding:
        refused = _refusal(
            relation, prefix_ids, required, interfaces, categories, evidence_chars
        )
        if refused is not None:
            return refused
        return cls(
            relation, prefix_ids, required, interfaces, categories, evidence_chars
        )


@total_entry("id_relation", "decide_id_relation")
def decide_id_relation(spec: IdRelationSpec, items: object) -> Decision | Finding:
    if type(spec) is not IdRelationSpec:
        return Finding("id_relation", "spec", "not an id relation spec")
    if not is_text_list(items):
        return Finding("id_relation", "items", "not a list of text")
    refusal = _RULES[spec.relation](spec, items)
    if refusal is not None:
        return refusal
    return Decision(spec.relation)


def _refusal(  # noqa: PLR0913, PLR0917
    relation: object,
    prefix_ids: object,
    required: object,
    interfaces: object,
    categories: object,
    evidence_chars: object,
) -> Finding | None:
    if type(relation) is not str or relation not in RELATIONS:
        return Finding("id_relation", diagnostic_subject(relation), "unknown relation")
    if type(prefix_ids) is not bool:
        return Finding("id_relation", "prefix_ids", "not a flag")
    for name, value in (
        ("required", required),
        ("interfaces", interfaces),
        ("categories", categories),
    ):
        if type(value) is not tuple or not all(type(item) is str for item in value):
            return Finding("id_relation", name, "not a tuple of text")
    if evidence_chars is not None and (
        type(evidence_chars) is not int or evidence_chars < 0
    ):
        return Finding("id_relation", "evidence_chars", "not a count")
    return None


def _covers(spec: IdRelationSpec, items: list[str] | tuple[str, ...]) -> Finding | None:
    present = decide_id_set(items, spec.prefix_ids)
    if isinstance(present, Finding):
        return Finding("id_relation", present.subject, present.details)
    return _missing(spec.required, present.value.ids)


def _needs_ids(
    spec: IdRelationSpec, items: list[str] | tuple[str, ...]
) -> Finding | None:
    identifiers: list[str] = []
    for item in items:
        identifier = _case_identifier(item)
        if identifier is None:
            return Finding("id_relation", diagnostic_subject(item), "malformed case")
        identifiers.append(identifier)
    return _missing(spec.required, identifiers)


def _fixed_ids(
    spec: IdRelationSpec, items: list[str] | tuple[str, ...]
) -> Finding | None:
    coverage = _covers(spec, items)
    if coverage is not None:
        return coverage
    for item in items:
        identifier = PrefixedItem(item).identifier
        if identifier not in spec.required:
            continue
        evidence = _verdict_evidence(item)
        if evidence is None:
            return Finding(
                "id_relation", diagnostic_subject(identifier), "invalid verdict"
            )
        if spec.evidence_chars is not None and len(evidence) < spec.evidence_chars:
            return Finding(
                "id_relation", diagnostic_subject(identifier), "short evidence"
            )
    return None


def _cross(spec: IdRelationSpec, items: list[str] | tuple[str, ...]) -> Finding | None:
    identifiers: list[str] = []
    for interface in spec.interfaces:
        identifier = PrefixedItem(interface).identifier
        if identifier is None:
            return Finding("id_relation", diagnostic_subject(interface), "no id")
        identifiers.append(identifier)
    pairs = [
        f"{identifier}.{category}"
        for identifier in identifiers
        for category in spec.categories
    ]
    covered: list[str] = []
    for item in items:
        identifier = _cell_identifier(item)
        if identifier is None:
            return Finding("id_relation", diagnostic_subject(item), "malformed item")
        if identifier not in pairs:
            return Finding("id_relation", diagnostic_subject(item), "unknown pair")
        covered.append(identifier)
    for pair in pairs:
        if pair not in covered:
            return Finding("id_relation", diagnostic_subject(pair), "missing pair")
    return None


def _missing(
    required: tuple[str, ...] | list[str], present: tuple[str, ...] | list[str]
) -> Finding | None:
    refusal = missing_identifiers(present, required)
    if refusal is None:
        return None
    return Finding("id_relation", diagnostic_subject(refusal.missing[0]), "missing id")


def _case_identifier(text: str) -> str | None:
    """The id of a case line 'ID | ARGV | EXPECT', or None when the line is not a case (CaseSpec.parse)."""
    head, separator, rest = text.partition("|")
    argv_text, second, expect_text = rest.rpartition("|")
    identifier = head.strip()
    if not separator or not second or not identifier or not argv_text.strip():
        return None
    try:
        argv = shlex.split(argv_text)
    except ValueError:
        return None
    if not argv or not _expectation_holds(expect_text):
        return None
    return identifier


def _expectation_holds(text: str) -> bool:
    """Whether an expectation parses (CaseExpectation.parse): exit=N then known keys, each with a value, one kind."""
    pairs = _expectation_pairs(text.strip())
    if pairs is None:
        return False
    if any(key != "exit" and not value for key, value in pairs.items()):
        return False
    kind = pairs.get("kind")
    if kind not in EXPECTATION_KINDS:
        return False
    if kind == "new" and ("baseline-contains" not in pairs or "protects" in pairs):
        return False
    if kind == "preserve" and ("protects" not in pairs or "baseline-contains" in pairs):
        return False
    try:
        int(pairs["exit"])
    except ValueError:
        return False
    return True


def _expectation_pairs(text: str) -> dict[str, str] | None:
    if not text.startswith("exit="):
        return None
    heads = [("exit", 0, len("exit="))] + [
        (match.group(1), match.start(), match.end())
        for match in EXPECTATION_KEY.finditer(text)
    ]
    pairs: dict[str, str] = {}
    for index, (key, _start, end) in enumerate(heads):
        if key in pairs:
            return None
        stop = heads[index + 1][1] if index + 1 < len(heads) else len(text)
        pairs[key] = text[end:stop]
    return pairs


def _cell_identifier(text: str) -> str | None:
    """The id of a matrix cell, or None when the cell is malformed (MatrixCell.parse)."""
    identifier = PrefixedItem(text).identifier
    head, separator, body = text.partition("=>")
    if identifier is None or not separator or head.strip() != identifier:
        return None
    stripped = body.strip()
    if stripped.startswith("n/a:"):
        reason = stripped[len("n/a:") :].strip()
        return identifier if len(reason) >= MIN_REASON else None
    case, second, expected = stripped.partition("=>")
    if not second or not case.strip() or not expected.strip():
        return None
    return identifier


def _verdict_evidence(item: str) -> str | None:
    """The evidence of a self-review verdict, or None when the answer is not a verdict (SelfReviewVerdict.parse)."""
    body = item.partition(":")[2].strip()
    if body.startswith("fixed:"):
        return body[len("fixed:") :].strip()
    if body.startswith("n/a:"):
        return body[len("n/a:") :].strip()
    word, _, evidence = body.partition(" - ")
    if word.strip() == "pass":
        return evidence.strip()
    return None


_RULES = {
    "covers": _covers,
    "needs_ids": _needs_ids,
    "fixed_ids": _fixed_ids,
    "cross": _cross,
}

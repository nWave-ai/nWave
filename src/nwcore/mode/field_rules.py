"""The declaration rules of one legacy field: the checks the legacy Field constructor makes, in its order, with its wording.

The first failing rule is the refusal. The value a person gives for the field is checked by the legacy package, not here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode.edge_category import DEFAULT_EDGE_CATEGORIES
from nwcore.mode.field_kind import FieldKind
from nwcore.mode.field_spec import FieldSpec
from nwcore.mode.first_defect import defect_when, first_defect
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.result.outcome import Built, Refused
from nwcore.review.printed_question_rows import shipped_ids_of_answerer


if TYPE_CHECKING:
    from nwcore.mode.field_reading import FieldReading


CONTRACTS = ("invariant", "law", "message", "stateless", "model")
PRE_FEATURE = "pre-feature"
REFACTOR = "refactor"
RUNS_ON_EXPECTATION = {PRE_FEATURE: "fail", REFACTOR: "pass"}
# The verifications a field may name: each is a check the record of that field runs, known to the executing tool by this name.
VERIFICATIONS = (
    "base-commit",
    "base-green",
    "chosen-green",
    "base-tree",
    "deviation-table",
    "design-without-document",
    "trunk-moved-verified",
    "architecture-tests",
    "chosen-test-files",
)


def declare_field(reading: FieldReading) -> Built[FieldSpec] | Refused:
    defect = first_defect(_declaration_defects(reading))
    if defect is not None:
        return legacy_refusal(defect)
    minimum = (
        reading.min_items
        if reading.min_items is not None
        else (1 if reading.required else 0)
    )
    if reading.max_items is not None and minimum > reading.max_items:
        return legacy_refusal(
            f"field '{reading.name}': min_items ({minimum}) exceeds max_items ({reading.max_items})"
        )
    covers = _optional_pair(reading.covers, "covers")
    if isinstance(covers, Refused):
        return covers
    needs_ids = _optional_pair(reading.needs_ids, "needs_ids")
    if isinstance(needs_ids, Refused):
        return needs_ids
    decides = _optional_pair(reading.decides, "decides")
    if isinstance(decides, Refused):
        return decides
    verifies = _pairs(reading.verifies, "verifies")
    if isinstance(verifies, Refused):
        return verifies
    if reading.after_craft and reading.contract not in ("law", "message"):
        return legacy_refusal(
            f"field '{reading.name}': after_craft applies to law and message contracts, whose generator and test names exist only in the committed change"
        )
    predicted_by = _optional_pair(reading.predicted_by, "predicted_by")
    if isinstance(predicted_by, Refused):
        return predicted_by
    decided_by = _optional_pair(reading.decided_by, "decided_by")
    if isinstance(decided_by, Refused):
        return decided_by
    rows = _rows_ids(reading)
    if isinstance(rows, Refused):
        return rows
    ids, locator_ids = rows.value
    return Built(
        FieldSpec(
            name=reading.name,
            kind=reading.kind,
            help=reading.help.strip(),
            required=reading.required,
            choices=reading.choices,
            min_items=minimum,
            max_items=reading.max_items,
            min_chars=reading.min_chars or 0,
            expect=reading.expect,
            covers=covers.value,
            covers_sentences=reading.covers_sentences,
            cross_with=reading.cross_with,
            categories=(reading.categories or DEFAULT_EDGE_CATEGORIES)
            if reading.cross_with is not None
            else (),
            needs_ids=needs_ids.value,
            prefix_ids=reading.prefix_ids,
            ids=ids,
            evidence_chars=reading.evidence_chars,
            decides=decides.value,
            contract=reading.contract,
            locator_ids=locator_ids,
            verifies=verifies.value,
            after_craft=reading.after_craft,
            runs_on=reading.runs_on,
            generated=reading.generated,
            predicted_by=predicted_by.value,
            decided_by=decided_by.value,
            checked_claims=reading.checked_claims,
            review=reading.review,
            must_fail=reading.must_fail,
            names_tests=reading.names_tests,
            compare_baseline=reading.compare_baseline,
            fallback=reading.fallback,
            verify=reading.verify,
            required_sizes=frozenset(reading.required_sizes),
            report=reading.report,
            bound=reading.bound,
            rows=reading.rows,
        )
    )


def _declaration_defects(reading: FieldReading) -> list[str | None]:
    name = reading.name
    kind = reading.kind
    ids = reading.ids
    references = [
        option
        for option in (
            reading.covers,
            reading.covers_sentences,
            reading.cross_with,
            reading.decides,
        )
        if option is not None
    ]
    if ids:
        references.append("ids")
    return [
        defect_when(
            not name
            or name.startswith("-")
            or "=" in name
            or any(c.isspace() for c in name),
            f"field name '{name}' must be one bare word",
        ),
        defect_when(not reading.help.strip(), f"field '{name}' needs a help sentence"),
        defect_when(
            (kind is FieldKind.ENUM) != bool(reading.choices),
            f"field '{name}': choices are required on enum fields and only allowed there",
        ),
        defect_when(
            reading.min_items is not None
            and (not kind.is_multi or reading.min_items < 0),
            f"field '{name}': min_items applies to multi-valued fields and cannot be negative",
        ),
        defect_when(
            reading.max_items is not None
            and (not kind.is_multi or reading.max_items < 1),
            f"field '{name}': max_items applies to multi-valued fields and must be at least 1",
        ),
        defect_when(
            reading.min_chars is not None
            and (kind is not FieldKind.TEXT or reading.min_chars < 0),
            f"field '{name}': min_chars applies to text fields and cannot be negative",
        ),
        defect_when(
            reading.expect is not None
            and (
                kind is not FieldKind.COMMAND or reading.expect not in ("pass", "fail")
            ),
            f"field '{name}': expect is 'pass' or 'fail' and applies to command fields",
        ),
        defect_when(
            len(references) > 1,
            f"field '{name}': choose one of covers, covers_sentences, cross_with, decides or ids",
        ),
        defect_when(
            reading.covers is not None and kind is not FieldKind.LIST,
            f"field '{name}': covers applies to list fields",
        ),
        defect_when(
            (reading.covers_sentences is not None or reading.cross_with is not None)
            and kind is not FieldKind.LIST,
            f"field '{name}': covers_sentences and cross_with apply to list fields",
        ),
        defect_when(
            reading.prefix_ids and reading.covers is None,
            f"field '{name}': prefix_ids is only meaningful with covers",
        ),
        defect_when(
            bool(ids) and kind is not FieldKind.LIST,
            f"field '{name}': ids applies to list fields",
        ),
        defect_when(
            bool(reading.categories) and reading.cross_with is None,
            f"field '{name}': categories applies to cross_with",
        ),
        defect_when(
            len(set(reading.categories)) != len(reading.categories),
            f"field '{name}': categories must be distinct",
        ),
        defect_when(
            reading.needs_ids is not None and kind is not FieldKind.CASES,
            f"field '{name}': needs_ids applies to cases fields",
        ),
        defect_when(
            reading.evidence_chars is not None
            and (not ids or reading.evidence_chars < 0),
            f"field '{name}': evidence_chars applies to fields with ids and cannot be negative",
        ),
        defect_when(
            reading.decides is not None and kind is not FieldKind.LIST,
            f"field '{name}': decides applies to list fields",
        ),
        defect_when(
            reading.contract is not None
            and (kind is not FieldKind.LIST or reading.contract not in CONTRACTS),
            f"field '{name}': contract is one of {', '.join(CONTRACTS)} and applies to list fields",
        ),
        defect_when(
            bool(reading.locator_ids)
            and (
                kind is not FieldKind.LIST or not set(reading.locator_ids) <= set(ids)
            ),
            f"field '{name}': locator_ids names ids of this field and applies to list fields with ids",
        ),
        defect_when(
            bool(reading.verifies) and kind is not FieldKind.LIST,
            f"field '{name}': verifies applies to list fields",
        ),
        defect_when(
            bool(reading.must_fail) and reading.runs_on != PRE_FEATURE,
            f"field '{name}': must_fail applies to a runs_on=pre-feature command",
        ),
        defect_when(
            reading.names_tests and kind is not FieldKind.LIST,
            f"field '{name}': names_tests applies to list fields: their names must occur in the declared test files",
        ),
        defect_when(
            reading.compare_baseline
            and (kind is not FieldKind.COMMAND or reading.expect is not None),
            f"field '{name}': compare_baseline applies to command fields without expect",
        ),
        defect_when(
            reading.fallback is not None and kind is not FieldKind.COMMAND,
            f"field '{name}': fallback applies to command fields",
        ),
        defect_when(
            reading.verify is not None and reading.verify not in VERIFICATIONS,
            f"field '{name}': verify is one of {', '.join(VERIFICATIONS)}",
        ),
        _runs_on_defect(reading),
        defect_when(
            reading.report is not None
            and (kind is not FieldKind.COMMAND or not reading.report.isidentifier()),
            f"field '{name}': report names the paths field that holds the command's report and applies to command fields",
        ),
        defect_when(
            reading.generated
            and (kind is not FieldKind.LIST or reading.contract != "law"),
            f"field '{name}': generated applies to law list fields",
        ),
        defect_when(
            reading.predicted_by is not None and kind is not FieldKind.CASES,
            f"field '{name}': predicted_by applies to cases fields",
        ),
        defect_when(
            reading.decided_by is not None and kind is not FieldKind.LIST,
            f"field '{name}': decided_by applies to list fields",
        ),
        defect_when(
            reading.checked_claims and kind is not FieldKind.TEXT,
            f"field '{name}': checked_claims applies to text fields",
        ),
        defect_when(
            reading.review and kind is not FieldKind.LIST,
            f"field '{name}': review applies to list fields",
        ),
    ]


def _runs_on_defect(reading: FieldReading) -> str | None:
    if reading.runs_on is None:
        return None
    expected = RUNS_ON_EXPECTATION.get(reading.runs_on)
    return defect_when(
        expected is None
        or reading.kind is not FieldKind.COMMAND
        or reading.expect != expected,
        f"field '{reading.name}': runs_on is 'pre-feature' with expect=fail, or 'refactor' with expect=pass, and applies to command fields",
    )


def _pair(text: str, option: str) -> Built[tuple[str, str]] | Refused:
    step_id, dot, field_name = text.partition(".")
    if dot and step_id and field_name:
        return Built((step_id, field_name))
    return legacy_refusal(f"{option} must read 'step.field', got '{text}'")


def _optional_pair(
    text: str | None, option: str
) -> Built[tuple[str, str] | None] | Refused:
    if text is None:
        return Built(None)
    pair = _pair(text, option)
    if isinstance(pair, Refused):
        return pair
    return Built(pair.value)


def _pairs(
    texts: tuple[str, ...], option: str
) -> Built[tuple[tuple[str, str], ...]] | Refused:
    pairs: list[tuple[str, str]] = []
    for text in texts:
        pair = _pair(text, option)
        if isinstance(pair, Refused):
            return pair
        pairs.append(pair.value)
    return Built(tuple(pairs))


def _rows_ids(
    reading: FieldReading,
) -> Built[tuple[tuple[str, ...], tuple[str, ...]]] | Refused:
    """The ids and locator ids of the field: those the answerer's catalog rows declare when the field names rows, else those written in the field."""
    if reading.rows is None:
        return Built((reading.ids, reading.locator_ids))
    if reading.ids or reading.locator_ids:
        return legacy_refusal(
            f"field '{reading.name}': rows names the answerer whose catalog rows give the ids, so ids and locator_ids are not written with it; remove them"
        )
    return shipped_ids_of_answerer(reading.rows)

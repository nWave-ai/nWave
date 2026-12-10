"""The rules that hold between the steps of one workflow: unique ids, known references, acyclic needs, and sizes on every
step or on none. The legacy Schema makes these checks after every step is declared, in this order.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode.field_kind import FieldKind
from nwcore.mode.first_defect import defect_when, first_defect
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.mode.step_spec import StepSpec


PROMISES_FIELD = "promises"


def check_workflow_rules(
    steps: tuple[StepSpec, ...],
) -> Built[tuple[StepSpec, ...]] | Refused:
    defect = (
        _duplicate_id_defect(steps)
        or _reference_defect(steps)
        or _cycle_defect(steps)
        or _sizes_defect(steps)
    )
    if defect is not None:
        return legacy_refusal(defect)
    return Built(steps)


def _duplicate_id_defect(steps: tuple[StepSpec, ...]) -> str | None:
    ids = tuple(step.id for step in steps)
    repeated = next(
        (step_id for index, step_id in enumerate(ids) if step_id in ids[:index]),
        None,
    )
    return defect_when(repeated is not None, f"step '{repeated}' is declared twice")


def _reference_defect(steps: tuple[StepSpec, ...]) -> str | None:
    by_id = {step.id: step for step in steps}
    return first_defect(
        message for step in steps for message in _step_reference_defects(step, by_id)
    )


def _step_reference_defects(
    step: StepSpec, by_id: dict[str, StepSpec]
) -> Iterable[str | None]:
    yield next(
        (
            f"step '{step.id}' needs unknown step '{need}'"
            for need in step.needs
            if need not in by_id
        ),
        None,
    )
    for field in step.fields:
        where = f"field '{step.id}.{field.name}'"
        if field.covers is not None:
            yield _list_reference_defect(
                by_id,
                where,
                "covers",
                field.covers,
                (FieldKind.LIST, FieldKind.SCENARIOS),
            )
        if field.decides is not None:
            yield _list_reference_defect(
                by_id, where, "decides", field.decides, (FieldKind.CONFLICTS,)
            )
        if field.needs_ids is not None:
            yield _list_reference_defect(
                by_id, where, "needs_ids", field.needs_ids, (FieldKind.LIST,)
            )
        if field.covers_sentences is not None:
            yield _sentence_reference_defect(step, field.name, field.covers_sentences)
        if field.cross_with is not None:
            source = step.field(field.cross_with)
            yield defect_when(
                source is None or source.kind is not FieldKind.LIST,
                f"{where} crosses with '{field.cross_with}', which is not a list field of the same step",
            )


def _list_reference_defect(
    by_id: dict[str, StepSpec],
    where: str,
    option: str,
    reference: tuple[str, str],
    kinds: tuple[FieldKind, ...],
) -> str | None:
    target_step, target_field = reference
    if target_step not in by_id:
        return f"{where} {option} unknown step '{target_step}'"
    source = by_id[target_step].field(target_field)
    if source is None or source.kind not in kinds:
        names = " or ".join(kind.value for kind in kinds)
        return f"{where} {option} '{target_step}.{target_field}', which is not a {names} field"
    return None


def _sentence_reference_defect(
    step: StepSpec, field_name: str, covers_sentences: str
) -> str | None:
    where = f"field '{step.id}.{field_name}'"
    source = step.field(covers_sentences)
    if source is None or source.kind is not FieldKind.PATHS:
        return f"{where} covers the sentences of '{covers_sentences}', which is not a paths field of the same step"
    promises = step.field(PROMISES_FIELD)
    if promises is None or promises.kind is not FieldKind.LIST:
        return f"{where} maps sentences to promises, so step '{step.id}' needs a list field '{PROMISES_FIELD}'"
    return None


def _cycle_defect(steps: tuple[StepSpec, ...]) -> str | None:
    by_id = {step.id: step for step in steps}
    settled: frozenset[str] = frozenset()
    for step in steps:
        message, settled = _visit(step.id, by_id, (), settled)
        if message is not None:
            return message
    return None


def _visit(
    step_id: str,
    by_id: dict[str, StepSpec],
    trail: tuple[str, ...],
    settled: frozenset[str],
) -> tuple[str | None, frozenset[str]]:
    if step_id in trail:
        cycle = [*trail[trail.index(step_id) :], step_id]
        return f"steps need each other in a cycle: {' -> '.join(cycle)}", settled
    if step_id in settled:
        return None, settled
    for need in by_id[step_id].needs:
        message, settled = _visit(need, by_id, (*trail, step_id), settled)
        if message is not None:
            return message, settled
    return None, settled | {step_id}


def _names_sizes(step: StepSpec) -> bool:
    """A step names its sizes either as a literal list or by a sizes key that Mode.resolved fills in."""
    return step.sizes is not None or step.sizes_key is not None


def _sizes_defect(steps: tuple[StepSpec, ...]) -> str | None:
    sized = [step for step in steps if _names_sizes(step)]
    if not sized or len(sized) == len(steps):
        return None
    unsized = next(step.id for step in steps if not _names_sizes(step))
    return f"step '{unsized}' names no sizes, but other steps do: a sized schema names the sizes of every step"

"""The declaration rules of one legacy step: the checks the legacy Step constructor makes, in its order, with its wording.

The first failing rule is the refusal. A step's fields are declared before its own rules run, as the legacy reader does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.mode.field_kind import FieldKind
from nwcore.mode.first_defect import defect_when, first_defect
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.mode.skill_name import SkillName
from nwcore.mode.step_spec import StepSpec
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.step_reading import StepReading


def declare_step(reading: StepReading) -> Built[StepSpec] | Refused:
    step_id = reading.id
    defect = first_defect(
        [
            defect_when(
                not step_id
                or step_id.startswith("-")
                or "=" in step_id
                or any(c.isspace() for c in step_id),
                f"step id '{step_id}' must be one bare word",
            ),
            defect_when(
                not reading.title.strip() or not reading.help.strip(),
                f"step '{step_id}' needs a title and a help sentence",
            ),
            defect_when(
                step_id in reading.needs,
                f"step '{step_id}' cannot need itself",
            ),
            _duplicate_field_defect(step_id, reading.fields),
            _fallback_defect(step_id, reading.fields),
        ]
    )
    if defect is not None:
        return legacy_refusal(defect)
    skills = _skills(reading.skills)
    if isinstance(skills, Refused):
        return skills
    duplicate_skill = len({skill.text for skill in skills.value}) != len(skills.value)
    defect = first_defect(
        [
            defect_when(duplicate_skill, f"step '{step_id}' names a skill twice"),
            defect_when(
                reading.sizes is not None
                and not set(reading.pauses) <= set(reading.sizes),
                f"step '{step_id}' pauses for a size it is not due in: pauses must be a subset of sizes",
            ),
            defect_when(
                reading.sizes is not None and reading.sizes_key is not None,
                f"step '{step_id}' names both sizes and sizes_key: a step takes its sizes from one place only",
            ),
        ]
    )
    if defect is not None:
        return legacy_refusal(defect)
    return Built(
        StepSpec(
            id=step_id,
            title=reading.title.strip(),
            help=reading.help.strip(),
            needs=reading.needs,
            repeat=reading.repeat,
            replay=reading.replay,
            verdict=reading.verdict,
            prereview=reading.prereview,
            fields=reading.fields,
            skills=skills.value,
            sizes=frozenset(reading.sizes) if reading.sizes is not None else None,
            pauses=frozenset(reading.pauses),
            sizes_key=reading.sizes_key,
        )
    )


def _duplicate_field_defect(step_id: str, fields: tuple[FieldSpec, ...]) -> str | None:
    names = [field.name for field in fields]
    repeated = next((name for name in names if names.count(name) > 1), None)
    return defect_when(
        repeated is not None,
        f"step '{step_id}' declares field '{repeated}' twice",
    )


def _fallback_defect(step_id: str, fields: tuple[FieldSpec, ...]) -> str | None:
    return first_defect(
        _fallback_defect_for(step_id, field, fields)
        for field in fields
        if field.fallback is not None
    )


def _fallback_defect_for(
    step_id: str, field: FieldSpec, fields: tuple[FieldSpec, ...]
) -> str | None:
    target = next((other for other in fields if other.name == field.fallback), None)
    return defect_when(
        target is None or target.kind is not FieldKind.COMMAND,
        f"step '{step_id}': field '{field.name}' falls back to '{field.fallback}', "
        "which must be a command field of the same step",
    )


def _skills(texts: tuple[str, ...]) -> Built[tuple[SkillName, ...]] | Refused:
    names: list[SkillName] = []
    for text in texts:
        name = SkillName.of(text)
        if isinstance(name, Refused):
            return name
        names.append(name.value)
    return Built(tuple(names))

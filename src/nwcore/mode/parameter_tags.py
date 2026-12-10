"""The parameters of an api = 1 mode, declared once by the tags of its entry templates.

A step's parameters are the tags of the template it names: each tag becomes one required field of the step, with the
kind the tag declares. The field goes through the legacy declaration owner (declare_field), so a tag is checked like any
other field. A name declared by two tags, or a step that declares its parameters both by [[step.field]] and by tags, is
refused: one declaration per parameter.

Pure: the template texts are read by the composition root and passed in.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from nwcore.mode.field_kind import FieldKind
from nwcore.mode.field_reading import FieldReading
from nwcore.mode.field_rules import declare_field
from nwcore.mode.parameter_kind import ParameterKind
from nwcore.mode.parameter_tag import ParameterTag, parameter_tags
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.mode import Mode


HELP_OF_KIND = {
    ParameterKind.TEXT: "a short text, given in one line",
    ParameterKind.FILE: "the path of an existing file",
}


def with_parameter_tags(
    mode: Mode, template_texts: Mapping[str, str]
) -> Built[Mode] | Refused:
    """The mode with each step of a template-declared parameter given the fields its tags declare, and the kind of each tag on the mode."""
    found = _tags_by_step(mode, template_texts)
    if isinstance(found, Refused):
        return found
    steps = []
    kinds: list[tuple[tuple[str, str], ParameterKind]] = []
    for step in mode.steps:
        if step.id not in found.value:
            steps.append(step)
            continue
        fields = [_declared_field(tag) for tag in found.value[step.id]]
        refused = next((field for field in fields if isinstance(field, Refused)), None)
        if refused is not None:
            return refused
        kinds += [((step.id, tag.name), tag.kind) for tag in found.value[step.id]]
        steps.append(replace(step, fields=tuple(field.value for field in fields)))
    return Built(replace(mode, steps=tuple(steps), parameter_kinds=tuple(kinds)))


def _tags_by_step(
    mode: Mode, template_texts: Mapping[str, str]
) -> Built[dict[str, tuple[ParameterTag, ...]]] | Refused:
    tags_by_step: dict[str, tuple[ParameterTag, ...]] = {}
    declared_in: dict[str, str] = {}
    defects: list[Defect] = []
    for step in mode.steps:
        template = mode.api.form_of(step.id).template
        if template is None:
            continue
        text = template_texts.get(template)
        if text is None:
            defects.append(
                Defect(
                    what=f"step '{step.id}' names template '{template}', whose text was not read",
                    why="a step's parameters are the tags of its template, so the template text is needed to declare them",
                    how=f"read the template file of '{template}' and pass its text in",
                    origin=f"template-text:{template}",
                )
            )
            continue
        tags = parameter_tags(text)
        tags_by_step[step.id] = tags
        if tags and step.fields:
            defects.append(
                Defect(
                    what=f"step '{step.id}' declares parameters both in [[step.field]] and in the tags of template '{template}'",
                    why="one parameter has one declaration, and two declarations of the same parameter could disagree",
                    how=f"remove the [[step.field]] entries of step '{step.id}', or remove the tags from template '{template}'",
                    origin=f"step-fields:{step.id}",
                )
            )
        for tag in tags:
            if tag.name in declared_in:
                defects.append(
                    Defect(
                        what=f"parameter '{tag.name}' is declared by step '{declared_in[tag.name]}' and again by step '{step.id}'",
                        why="one name is one command-line option, one help line and one handoff key, so a name declared twice has no single owner",
                        how=f"keep the tag '{tag.name}' in one template and rename the other tag",
                        origin=f"parameter:{tag.name}",
                    )
                )
            declared_in.setdefault(tag.name, step.id)
    return checked(tags_by_step, defects)


def _declared_field(tag: ParameterTag) -> Built[FieldSpec] | Refused:
    """One tag as a field of its step: the legacy declaration owner decides it, exactly as for a [[step.field]] entry."""
    return declare_field(_reading(tag))


def _reading(tag: ParameterTag) -> FieldReading:
    return FieldReading(
        name=tag.name,
        kind=FieldKind.TEXT,
        help=HELP_OF_KIND[tag.kind],
        required=True,
        choices=(),
        min_items=None,
        max_items=None,
        min_chars=None,
        expect=None,
        covers=None,
        covers_sentences=None,
        cross_with=None,
        categories=(),
        needs_ids=None,
        prefix_ids=False,
        ids=(),
        evidence_chars=None,
        decides=None,
        contract=None,
        locator_ids=(),
        verifies=(),
        after_craft=False,
        runs_on=None,
        generated=False,
        predicted_by=None,
        decided_by=None,
        checked_claims=False,
        review=False,
        must_fail=(),
        names_tests=False,
        compare_baseline=False,
        fallback=None,
        verify=None,
        report=None,
        bound=None,
        required_sizes=(),
    )

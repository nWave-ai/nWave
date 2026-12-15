"""The usage line of one declared field: its name, its facts, the form it is given in, an example and its help.

A pure port of the legacy Field.describe. The facts follow the legacy order; the form comes from ParameterForm, the one
reader of a field's repetition, and the example from field_example.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.params.field_example import example_of
from nwcore.params.parameter_form import ParameterForm


if TYPE_CHECKING:
    from nwcore.mode.field_spec import FieldSpec
    from nwcore.mode.parameter_kind import ParameterKind


def field_line(field: FieldSpec, kind: ParameterKind | None) -> str:
    form = ParameterForm.of(field.kind)
    kind_word = kind.value if kind is not None else field.kind.value
    facts = [kind_word, "required" if field.required else "optional"]
    if field.choices:
        facts.append("choices=" + "|".join(field.choices))
    if field.min_chars:
        facts.append(f"min_chars={field.min_chars}")
    if form.repeated and field.min_items:
        facts.append(f"min_items={field.min_items}")
    if field.max_items is not None:
        facts.append(f"max_items={field.max_items}")
    if field.expect:
        facts.append(f"expect={field.expect}")
    if field.covers is not None:
        facts.append(f"covers={field.covers[0]}.{field.covers[1]}")
    if field.covers_sentences is not None:
        facts.append(f"covers_sentences={field.covers_sentences}")
    if field.cross_with is not None:
        facts.append(f"cross_with={field.cross_with}")
        facts.append("categories=" + "|".join(field.categories))
    if field.needs_ids is not None:
        facts.append(f"needs_ids={field.needs_ids[0]}.{field.needs_ids[1]}")
    if field.prefix_ids:
        facts.append("prefix_ids")
    if field.ids:
        facts.append("ids=" + ",".join(field.ids))
    if field.evidence_chars is not None:
        facts.append(f"evidence_chars={field.evidence_chars}")
    if field.decides is not None:
        facts.append(f"decides={field.decides[0]}.{field.decides[1]}")
    if field.runs_on is not None:
        facts.append(f"runs_on={field.runs_on}")
    if field.generated:
        facts.append("generated")
    if field.predicted_by is not None:
        facts.append(f"predicted_by={field.predicted_by[0]}.{field.predicted_by[1]}")
    if field.decided_by is not None:
        facts.append(f"decided_by={field.decided_by[0]}.{field.decided_by[1]}")
    if field.checked_claims:
        facts.append("checked_claims")
    if field.review:
        facts.append("review")
    return (
        f"{field.name} ({', '.join(facts)}; give as {form.give(field.name)}; "
        f"for example {example_of(field, kind)}): {field.help}"
    )

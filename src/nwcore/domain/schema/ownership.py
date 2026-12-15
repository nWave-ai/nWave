"""Ownership: a retained identity may appear only in the list and retained parent that issued it.

The rules supply the retained-parent remedy and the refusal wording of an id that does not belong. The caller supplies
the prior references, the prior-row lookup and the shape projection, because those read the handoff's own parts.
"""

from collections.abc import Mapping

from nwcore.domain.schema.check import id_defects
from nwcore.domain.schema.field_units import field_units
from nwcore.domain.schema.retained import has_retained_id
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.domain.schema.value_problem import ValueProblem
from nwcore.record.record import Record
from nwcore.result.defect import Defect


def ownership_defects(  # noqa: PLR0913, PLR0917 - the rules, the retained-row lookup, the schema node, the value, the prior handoff, its path, the shape errors and the references are the eight inputs of an ownership check
    rules,
    prior_row,
    spec,
    value,
    previous,
    path,
    shape_errors=(),
    references=None,
):
    """The defects of a value that reuses a retained id outside its owner.

    ``references`` are the prior reference targets and ``prior_row(spec, child, previous, facts)`` looks up the
    retained row a child replaces.
    """
    known = (
        references.known - references.blocked if references is not None else frozenset()
    )
    if not has_retained_id(rules, spec, value, known):
        return ()
    if shape_errors:
        value = field_units(
            spec,
            value,
            path,
            Record(
                (problem.path, problem)
                for problem in shape_errors
                if isinstance(problem, ValueProblem)
            ),
        )

    def owned(current_spec, current, old, site):
        if (
            not current_spec.has_ids
            or current is None
            or isinstance(old, UnavailableInput)
        ):
            return ()
        if current_spec.kind == "choice":
            alternative = (
                current_spec.index.get(current.get(current_spec.discriminator))
                if isinstance(current, Mapping)
                and isinstance(current.get(current_spec.discriminator), str)
                else None
            )
            return owned(alternative, current, old, site) if alternative else ()
        if current_spec.kind == "array":
            return tuple(
                defect
                for index, child in enumerate(
                    current if isinstance(current, (tuple, list)) else ()
                )
                for defect in owned(
                    current_spec.members[0],
                    child,
                    prior_row(current_spec.members[0], child, old, previous.facts),
                    f"{site}[{index}]",
                )
            )
        if not isinstance(current, Mapping):
            return ()
        if (
            current_spec.identity
            and "id" in current
            and (
                not isinstance(current["id"], str)
                or id_defects(rules, current_spec.identity, current["id"], "")
                or current["id"] not in known
            )
        ):
            return ()
        if current_spec.kind == "table":
            return tuple(
                defect
                for name, child in current.items()
                for defect in owned(
                    current_spec.members[0],
                    child,
                    (old or {}).get(name),
                    site + "." + name,
                )
            )
        local = (
            (
                Defect(
                    f"DanglingReference: {site}.id",
                    f"Id {current['id']} does not belong to this retained parent and list.",
                    rules.retained_parent_how,
                ),
            )
            if current_spec.identity
            and isinstance(current.get("id"), str)
            and current["id"] in known
            and (old or {}).get("id") != current["id"]
            else ()
        )
        return (
            *local,
            *(
                defect
                for name, child_spec in current_spec.id_children
                if name in current
                for defect in owned(
                    child_spec, current[name], (old or {}).get(name), site + "." + name
                )
            ),
        )

    return owned(
        spec,
        value,
        getattr(previous, path, None),
        path,
    )

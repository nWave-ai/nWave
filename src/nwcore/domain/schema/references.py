"""Reference checks: each identity a document cites must name a known target of the kind its field declares.

A negative lookup needs its namespace; a unique known identity needs only its own unit. The rules name the
observation word that stands for an unassigned observation, the slice kind, the link groups that cite slices, and
the remedy wording of each refusal.
"""

from collections.abc import Mapping

from nwcore.domain.schema.check import check
from nwcore.domain.schema.table_reference import TableReference
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


def reference_available(rules, identity, targets):
    return identity not in targets.blocked and (
        identity in targets.known
        or identity == rules.observation_word
        or not identity.startswith(targets.unproduced_kinds)
    )


def reference_known(rules, spec, group, identity, targets):
    if group in rules.slice_groups:
        return targets.slices is not None and identity in targets.slices
    if spec.members:
        return identity in targets.known and identity.startswith(spec.members)
    return identity == rules.observation_word or identity in targets.known


def table_reference_defects(rules, references, targets):
    def inspect(reference):
        scalar = checked(
            reference.identity,
            check(rules, rules.reference, reference.identity, reference.path),
        )
        if isinstance(scalar, Refused):
            return scalar.defects
        if scalar.value.startswith(reference.kind) and not reference_available(
            rules, scalar.value, targets
        ):
            return ()
        identities = (
            targets.slices if reference.kind == rules.slice_kind else targets.known
        )
        return (
            (
                Defect(
                    f"DanglingReference: {reference.path}",
                    f"Unknown {reference.kind} target {reference.identity}.",
                    rules.table_how,
                ),
            )
            if not scalar.value.startswith(reference.kind)
            or (identities is not None and scalar.value not in identities)
            else ()
        )

    return tuple(defect for reference in references for defect in inspect(reference))


def references(rules, spec, value, targets, path=""):
    if not spec.has_references or value is None:
        return ()
    if spec.kind == "choice":
        if (
            isinstance(value, Mapping)
            and isinstance(value.get(spec.discriminator), str)
            and value[spec.discriminator] in spec.index
        ):
            return references(
                rules, spec.index[value[spec.discriminator]], value, targets, path
            )
        return ()
    if spec.kind == "array":
        return (
            tuple(
                defect
                for index, child in enumerate(value)
                for defect in references(
                    rules, spec.members[0], child, targets, f"{path}[{index}]"
                )
            )
            if isinstance(value, (tuple, list))
            else ()
        )
    if not isinstance(value, Mapping):
        return ()
    if spec.kind == "table":
        return (
            *table_reference_defects(
                rules,
                tuple(
                    TableReference(spec.key_reference, name, path + "." + name)
                    for name in value
                ),
                targets,
            ),
            *(
                defect
                for name, child in value.items()
                for defect in references(
                    rules, spec.members[0], child, targets, path + "." + name
                )
            ),
        )
    local = tuple(
        Defect(
            f"DanglingReference: {path}.{name}.{identity}",
            f"Unknown reference {identity}.",
            rules.reference_how,
        )
        for name in spec.reference_fields
        if isinstance(value.get(name), (tuple, list))
        for index, raw in enumerate(value[name])
        for scalar in (
            checked(
                raw,
                check(
                    rules, spec.index[name].members[0], raw, f"{path}.{name}[{index}]"
                ),
            ),
        )
        if isinstance(scalar, Built)
        for identity in (scalar.value,)
        if reference_available(rules, identity, targets)
        if not reference_known(
            rules, spec.index[name].members[0], name, identity, targets
        )
    )
    nested = tuple(
        defect
        for name, child_spec in spec.reference_children
        if name in value
        for defect in references(
            rules, child_spec, value[name], targets, (path + "." + name).lstrip(".")
        )
    )
    return (*local, *nested)

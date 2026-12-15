"""Whether a document value holds an identity it retains from the prior handoff, and whether it cites a kind."""

from collections.abc import Mapping

from nwcore.domain.schema.check import check, id_defects


def has_retained_id(rules, spec, value, known):
    if not spec.has_ids or value is None:
        return False
    if spec.kind == "array":
        return isinstance(value, (tuple, list)) and any(
            has_retained_id(rules, spec.members[0], child, known) for child in value
        )
    if not isinstance(value, Mapping):
        return False
    if spec.kind == "choice":
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value.get(spec.discriminator), str)
            else None
        )
        return alternative is not None and has_retained_id(
            rules, alternative, value, known
        )
    if spec.kind == "table":
        return any(
            has_retained_id(rules, spec.members[0], child, known)
            for child in value.values()
        )
    if spec.identity and "id" in value:
        identity = value["id"]
        return (
            isinstance(identity, str)
            and not id_defects(rules, spec.identity, identity, "")
            and identity in known
        )
    return any(
        has_retained_id(rules, child_spec, value[name], known)
        for name, child_spec in spec.id_children
        if name in value
    )


def mentions_id_kinds(rules, spec, value, kinds):
    if not spec.has_references or value is None:
        return False
    if spec.kind == "array":
        return isinstance(value, (tuple, list)) and any(
            mentions_id_kinds(rules, spec.members[0], child, kinds) for child in value
        )
    if not isinstance(value, Mapping):
        return False
    if spec.kind == "choice":
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value.get(spec.discriminator), str)
            else None
        )
        return alternative is not None and mentions_id_kinds(
            rules, alternative, value, kinds
        )
    if spec.kind == "table":
        return (
            spec.key_reference in kinds
            and any(
                not check(rules, rules.reference, identity, "") for identity in value
            )
        ) or any(
            mentions_id_kinds(rules, spec.members[0], child, kinds)
            for child in value.values()
        )
    return any(
        isinstance(identity, str)
        and identity.startswith(kinds)
        and not check(rules, spec.index[name].members[0], identity, "")
        for name in spec.reference_fields
        if isinstance(value.get(name), (tuple, list))
        for identity in value[name]
    ) or any(
        mentions_id_kinds(rules, child_spec, value[name], kinds)
        for name, child_spec in spec.reference_children
        if name in value
    )

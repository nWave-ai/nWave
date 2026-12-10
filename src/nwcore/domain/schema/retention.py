"""Retention: a row that repeats a retained row keeps its identity, found by its id or by its content.

The rules name the identity kinds whose rows are matched by content and the fields a dependency link is resolved
through. A row without an id and with no retained match is new; it is issued an identity only when built.
"""

from collections.abc import Mapping
from functools import reduce

from nwcore.domain.schema.check import id_defects
from nwcore.domain.schema.content import content_of
from nwcore.domain.schema.expand import expanded
from nwcore.domain.schema.ids import ids
from nwcore.domain.schema.inspected_fields import InspectedFields
from nwcore.domain.schema.unavailable import unavailable
from nwcore.domain.schema.unavailable_input import UnavailableInput


def prior_row(  # noqa: PLR0913, PLR0917 - the rules, the schema node, the child, the prior rows, the facts and the content are the six inputs of a retained-row match
    rules, spec, child, previous, facts, content=None
):
    if not spec.has_ids or not isinstance(child, Mapping):
        return None
    if isinstance(previous, UnavailableInput):
        return previous
    if isinstance(child.get("id"), UnavailableInput):
        return child["id"]
    rows = previous if isinstance(previous, (tuple, list)) else ()
    if child.get("id"):
        return next(
            (
                entry
                for entry in rows
                if isinstance(entry, Mapping) and entry.get("id") == child["id"]
            ),
            None,
        )
    if spec.identity in rules.content_keyed:
        return None
    meaning = content_of(child) if content is None else content
    if isinstance(child, InspectedFields):
        missing = unavailable(meaning)
        if missing is not None:
            return missing
    if not isinstance(facts, (InspectedFields, UnavailableInput)):
        return next(
            (
                entry
                for entry in rows
                if isinstance(entry, Mapping)
                and content_of(expanded(spec, entry, facts)) == meaning
            ),
            None,
        )
    candidates = tuple(
        (entry, content_of(expanded(spec, entry, facts)))
        for entry in rows
        if isinstance(entry, Mapping)
    )
    matched = next(
        (
            entry
            for entry, content in candidates
            if unavailable(content) is None and content == meaning
        ),
        None,
    )
    return (
        matched
        if matched is not None
        else next(
            (
                missing
                for _, content in candidates
                if (missing := unavailable(content)) is not None
            ),
            None,
        )
    )


def retained_rows(rules, value, previous, facts, spec=None):
    if spec is not None and spec.identity in rules.content_keyed:
        return tuple((row, content_of(row), index) for index, row in enumerate(value))
    observation = rules.observation_field
    dependency = rules.dependency_field
    observations = {
        facts[row[observation]]: row["id"]
        for row in (previous if isinstance(previous, (tuple, list)) else ())
        if isinstance(row, Mapping)
        and isinstance(facts, Mapping)
        and isinstance(row.get(observation), str)
        and isinstance(facts.get(row[observation]), str)
        and isinstance(row.get("id"), str)
    }

    def content(row):
        raw = content_of(row)
        return (
            {
                **raw,
                dependency: tuple(
                    observations.get(reference, reference)
                    for reference in row[dependency]
                ),
            }
            if isinstance(row, Mapping)
            and isinstance(row.get(dependency), (tuple, list))
            else raw
        )

    def retain(groups, indexed):
        position, row = indexed
        key = content(row)
        match = next(
            (
                index
                for index, (_, prior_key, _) in enumerate(groups)
                if prior_key == key
            ),
            None,
        )
        if match is None:
            return (*groups, (row, key, position))
        prior, _, _ = groups[match]
        if isinstance(row, Mapping) and row.get("id") and not prior.get("id"):
            return tuple(
                (row, key, position) if index == match else group
                for index, group in enumerate(groups)
            )
        return groups

    return reduce(retain, enumerate(value), ())


def project_ids(  # noqa: PLR0913, PLR0917 - the rules, the schema node, the value, the prior value, the facts and the inspection are the six inputs of a projection
    rules, spec, value, previous, facts, inspection
):
    """Resolve retained identities without issuing identities for new content."""
    if not spec.has_ids or isinstance(previous, UnavailableInput):
        return ()
    if spec.kind == "choice":
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value, Mapping)
            and isinstance(value.get(spec.discriminator), str)
            else None
        )
        return (
            project_ids(rules, alternative, value, previous, facts, inspection)
            if alternative
            else ids(spec, previous)
        )
    if spec.kind == "array":
        if not isinstance(value, (tuple, list)):
            return ids(spec, previous)
        child_spec = spec.members[0]
        if any(
            inspection.child(f"[{index}]").unavailable()
            and not (
                isinstance(child, Mapping)
                and isinstance(child.get("id"), str)
                and rules.identity.fullmatch(child["id"])
            )
            for index, child in enumerate(value)
        ):
            return ids(spec, previous)
        return tuple(
            identity
            for child, meaning, index in retained_rows(
                rules, value, previous, facts, child_spec
            )
            for identity in project_ids(
                rules,
                child_spec,
                child,
                prior_row(rules, child_spec, child, previous, facts, meaning),
                facts,
                inspection.child(f"[{index}]"),
            )
        )
    if not isinstance(value, Mapping):
        return ids(spec, previous)
    if spec.kind == "table":
        return tuple(
            identity
            for name, child in value.items()
            for identity in project_ids(
                rules,
                spec.members[0],
                child,
                (previous or {}).get(name),
                facts,
                inspection.child("." + name),
            )
        )
    identity = value.get("id") or (
        (previous or {}).get("id") if spec.identity else None
    )
    return (
        *(
            (identity,)
            if spec.identity
            and isinstance(identity, str)
            and not id_defects(rules, spec.identity, identity, "")
            else ()
        ),
        *(
            identity
            for name, child_spec in spec.id_children
            if name in value
            for identity in project_ids(
                rules,
                child_spec,
                value[name],
                (previous or {}).get(name),
                facts,
                inspection.child("." + name),
            )
        ),
    )

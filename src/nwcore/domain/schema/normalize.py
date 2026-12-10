"""Normalization of a document value against its schema: absent declared fields drop out and keyed targets are kept."""

from collections.abc import Mapping

from nwcore.domain.schema.absent import absent
from nwcore.domain.schema.normalized_input import NormalizedInput
from nwcore.domain.schema.table_reference import TableReference
from nwcore.record.freeze import freeze
from nwcore.record.record import Record


def normalized_value(spec, value):
    """Normalize a subtree that cannot contain keyed references, without path bookkeeping."""
    if value is None or isinstance(value, (str, int, float)):
        return value
    if spec is None:
        return freeze(value)
    if spec.kind == "choice" and isinstance(value, Mapping):
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value.get(spec.discriminator), str)
            else None
        )
        return normalized_value(alternative, value)
    if spec.kind == "array" and isinstance(value, (tuple, list)):
        return tuple(normalized_value(spec.members[0], child) for child in value)
    if spec.kind == "record" and isinstance(value, Mapping):
        return Record(
            (name, normalized_value(spec.index.get(name), child))
            for name, child in value.items()
            if name not in spec.allowed or not absent(child)
        )
    return freeze(value)


def normalize_input(spec, value, path=""):
    """Normalize declared fields while retaining unknown keys and absent table targets."""
    if spec is None or not spec.has_table_references:
        return NormalizedInput(normalized_value(spec, value))
    if spec.kind == "choice" and isinstance(value, Mapping):
        alternative = (
            spec.index.get(value.get(spec.discriminator))
            if isinstance(value.get(spec.discriminator), str)
            else None
        )
        return normalize_input(alternative, value, path)
    if spec.kind == "array" and isinstance(value, (tuple, list)):
        children = tuple(
            normalize_input(spec.members[0], child, f"{path}[{index}]")
            for index, child in enumerate(value)
        )
        return NormalizedInput(
            tuple(child.value for child in children),
            tuple(
                reference for child in children for reference in child.absent_references
            ),
        )
    if spec.kind in ("record", "table") and isinstance(value, Mapping):

        def member(pair):
            name, child = pair
            child_path = (path + "." + name).lstrip(".")
            child_spec = (
                spec.members[0] if spec.kind == "table" else spec.index.get(name)
            )
            declared = spec.kind == "table" or name in spec.allowed
            if declared and absent(child) and not (spec.kind == "table" and spec.total):
                omitted = (
                    (TableReference(spec.key_reference, name, child_path),)
                    if spec.kind == "table" and spec.key_reference
                    else ()
                )
                return None, omitted
            normalized = normalize_input(child_spec, child, child_path)
            return (name, normalized.value), normalized.absent_references

        children = tuple(map(member, value.items()))
        return NormalizedInput(
            Record(entry for entry, _ in children if entry is not None),
            tuple(reference for _, references in children for reference in references),
        )
    return NormalizedInput(freeze(value))

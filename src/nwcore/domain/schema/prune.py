"""Pruning of a handoff's facts: only the fact texts that some part still references are kept."""

from dataclasses import replace

from nwcore.record.freeze import freeze
from nwcore.record.record import Record


def fact_references(spec, value):
    if value is None or not spec.has_text:
        return ()
    if spec.kind == "text":
        return (value,)
    if spec.kind == "choice":
        return fact_references(spec.index[value[spec.discriminator]], value)
    if spec.kind in ("array", "table"):
        children = value.values() if spec.kind == "table" else value
        return tuple(
            identity
            for child in children
            for identity in fact_references(spec.members[0], child)
        )
    if spec.kind == "record":
        return tuple(
            identity
            for name, child_spec in spec.text_children
            if name in value
            for identity in fact_references(child_spec, value[name])
        )
    return ()


def prune(parts, handoff, **changes):
    """Prune the requested projection before constructing its canonical identity index."""
    referenced = {
        identity
        for name, spec in parts
        for identity in fact_references(spec, changes.get(name, getattr(handoff, name)))
    }
    source_facts = changes.get("facts", handoff.facts)
    facts = Record(
        (identity, freeze(text))
        for identity, text in source_facts.items()
        if identity in referenced
    )
    if (
        not changes
        and len(facts) == len(source_facts)
        and all(facts[identity] is text for identity, text in source_facts.items())
    ):
        return handoff
    return replace(handoff, **{**changes, "facts": facts})

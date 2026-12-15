"""The builder: a checked document value becomes a built record, issuing and interning identities as it goes."""

from functools import reduce

from nwcore.domain.schema.absent import absent
from nwcore.domain.schema.identity import intern, issue
from nwcore.domain.schema.retention import prior_row, retained_rows
from nwcore.record.record import Record


def build(  # noqa: PLR0913, PLR0917 - the rules, the schema node, the value, the prior value, the facts and the counters are the six inputs of a build
    rules, spec, value, previous, facts, counters
):
    if spec.kind == "text":
        return intern(facts, counters, value, rules.fact_kind)
    if spec.kind in rules.passthrough_kinds:
        return value, facts, counters
    if spec.kind == "choice":
        alternative = spec.index[value[spec.discriminator]]
        built, facts, counters = build(
            rules,
            alternative,
            value,
            previous,
            facts,
            counters,
        )
        return (
            Record(((spec.discriminator, value[spec.discriminator]), *built.items())),
            facts,
            counters,
        )
    if spec.kind == "array":
        child_spec = spec.members[0]
        retained = retained_rows(rules, value, previous, facts, child_spec)

        def item(state, retained):
            result, facts, counters = state
            child, content, _ = retained
            old = prior_row(rules, child_spec, child, previous, facts, content)
            built, facts, counters = build(
                rules, child_spec, child, old, facts, counters
            )
            return (*result, built), facts, counters

        return reduce(item, retained, ((), facts, counters))
    if spec.kind == "table":

        def item(state, pair):
            result, facts, counters = state
            name, child = pair
            built, facts, counters = build(
                rules,
                spec.members[0],
                child,
                (previous or {}).get(name),
                facts,
                counters,
            )
            return (*result, (name, built)), facts, counters

        entries, facts, counters = reduce(item, value.items(), ((), facts, counters))
        return Record(entries), facts, counters
    identity = value.get("id") or (
        (previous or {}).get("id") if spec.identity else None
    )
    if spec.identity and not identity:
        identity, counters = issue(counters, spec.identity)
    initial = (("id", identity),) if identity else ()

    def member(state, pair):
        result, facts, counters = state
        name, child_spec = pair
        if name not in value or absent(value[name]):
            return state
        child, facts, counters = build(
            rules,
            child_spec,
            value[name],
            (previous or {}).get(name),
            facts,
            counters,
        )
        return (*result, (name, child)), facts, counters

    entries, facts, counters = reduce(member, spec.members, (initial, facts, counters))
    return Record(entries), facts, counters

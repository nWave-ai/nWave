"""The checker: a document value against its schema node, each refusal a located defect.

The checker names no step, role or tool. The rules supply the identity grammar, the leaf grammars and every remedy
text; the schema supplies the shape. A refusal names the document path it concerns, the rule it breaks and the fix.
"""

from collections.abc import Mapping

from nwcore.domain.schema.absent import absent
from nwcore.domain.schema.missing import missing_kind
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.domain.schema.value_problem import ValueProblem, invalid
from nwcore.record.empty import EMPTY
from nwcore.record.record import Record


def _refuse(rules, path, why, missing=False, id_kinds=()):
    return invalid(path, why, missing, id_kinds, how=rules.default_how)


def id_defects(rules, prefix, value, path, why=None):
    """A present identity must belong to its namespace; an absent one is handled by the caller."""
    if absent(value):
        return ()
    if (
        isinstance(value, str)
        and value.startswith(prefix)
        and rules.identity.fullmatch(value)
    ):
        return ()
    return (
        _refuse(
            rules,
            path,
            why
            if why is not None
            else f"Expected an existing {prefix or 'record'} id, or omit id to create a record.",
            id_kinds=(prefix,) if prefix != rules.fact_kind else (),
        ),
    )


def _canonical_text(rules, path, value, facts):
    if not rules.fact_identity.fullmatch(value):
        return (
            (_refuse(rules, path, "Text contains NUL or invalid Unicode."),)
            if rules.invalid_text.search(value)
            else id_defects(rules, rules.fact_kind, value, path)
        )
    if facts is None:
        return ()
    return (
        ()
        if value in facts
        else (
            ValueProblem(
                f"DanglingReference: {path}",
                f"Unknown fact {value}.",
                rules.fact_how,
                path,
            ),
        )
    )


def _grammar_text(rules, spec, path, value):
    if "\0" in value if value.isascii() else rules.invalid_text.search(value):
        return (_refuse(rules, path, "Text contains NUL or invalid Unicode."),)
    if spec.kind in rules.text_leaves:
        predicate, message = rules.text_leaves[spec.kind]
        if not predicate(spec, value):
            return (_refuse(rules, path, message),)
    if spec.kind in ("line", "command") and (
        not value or value != value.strip() or rules.line_boundary.search(value)
    ):
        return (
            _refuse(
                rules,
                path,
                "Single-line field is empty, contains a line boundary, or has edge whitespace.",
            ),
        )
    return ()


def check(  # noqa: PLR0913, PLR0917 - the rules, the schema node, the value, its path, the canonical mode and the fact table are the checker's six inputs; the bound entry point in nwdes.schema_engine fixes the first
    rules, spec, value, path, canonical=False, facts=EMPTY
):
    if isinstance(value, UnavailableInput):
        return (value.defect,)
    if spec.kind in rules.text_kinds:
        if not isinstance(value, str):
            return (_refuse(rules, path, "Expected text."),)
        if spec.kind == "text" and canonical:
            return _canonical_text(rules, path, value, facts)
        return _grammar_text(rules, spec, path, value)
    if spec.kind == "enum":
        return (
            ()
            if value in spec.members
            else (_refuse(rules, path, "Unknown enum spelling."),)
        )
    if spec.kind in rules.spellings:
        return (
            ()
            if rules.spellings[spec.kind](spec, value)
            else (_refuse(rules, path, "Unknown enum spelling."),)
        )
    if spec.kind == "array":
        if not isinstance(value, (list, tuple)):
            return (_refuse(rules, path, "Expected a list.", id_kinds=spec.id_kinds),)
        return (
            *(
                (
                    _refuse(
                        rules,
                        path,
                        "List requires at least one element.",
                        id_kinds=spec.id_kinds,
                    ),
                )
                if len(value) < spec.minimum
                else ()
            ),
            *(
                defect
                for index, child in enumerate(value)
                for defect in check(
                    rules, spec.members[0], child, f"{path}[{index}]", canonical, facts
                )
            ),
        )
    if spec.kind == "choice":
        if (
            not isinstance(value, Mapping)
            or not isinstance(value.get(spec.discriminator), str)
            or value[spec.discriminator] not in spec.index
        ):
            return (
                _refuse(
                    rules,
                    path,
                    "Expected one declared " + spec.discriminator + " alternative.",
                    id_kinds=spec.id_kinds,
                ),
            )
        alternative = spec.index[value[spec.discriminator]]
        return check(
            rules,
            alternative,
            {
                name: child
                for name, child in value.items()
                if name != spec.discriminator
            },
            path,
            canonical,
            facts,
        )
    if not isinstance(value, Mapping):
        return (_refuse(rules, path, "Expected an object.", id_kinds=spec.id_kinds),)
    if spec.kind == "table":
        return tuple(
            defect
            for name, child in value.items()
            for defect in (
                *(
                    id_defects(rules, spec.key_shape, name, path + "." + name)
                    if spec.key_shape
                    else ()
                ),
                *check(
                    rules,
                    spec.members[0],
                    child,
                    path + "." + name,
                    canonical,
                    facts,
                ),
            )
        )
    members = spec.index
    allowed = spec.allowed
    data = value._index if isinstance(value, Record) else value
    return (
        *(
            (
                _refuse(
                    rules,
                    path + ".id",
                    "Canonical record identity is missing.",
                    True,
                    (spec.identity,),
                ),
            )
            if spec.identity and canonical and absent(data.get("id"))
            else id_defects(rules, spec.identity, data["id"], path + ".id")
            if spec.identity and "id" in data
            else ()
        ),
        *(
            ()
            if isinstance(value, Record) and value._index.keys() <= allowed
            else tuple(
                _refuse(rules, path + "." + name, "Unknown field.")
                for name in data
                if name not in allowed
            )
        ),
        *(
            _refuse(
                rules,
                path + "." + name,
                "List requires at least one element."
                if members[name].kind == "array"
                else "Required value is missing.",
                missing_kind(spec, members[name]),
                members[name].id_kinds,
            )
            for name in spec.required_fields
            if name not in data or absent(data[name])
        ),
        *(
            defect
            for name, child in data.items()
            if name in members and not absent(child)
            for defect in check(
                rules, members[name], child, path + "." + name, canonical, facts
            )
        ),
        *(
            (
                _refuse(
                    rules, path, "Choose only one of " + ", ".join(spec.exclusive) + "."
                ),
            )
            if spec.exclusive
            and sum(not absent(data.get(name)) for name in spec.exclusive) > 1
            else ()
        ),
    )

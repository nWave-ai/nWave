"""Identity defects: an invented or conflicting id in a value a role supplies, judged against the prior references."""

from collections.abc import Mapping

from nwcore.domain.schema.check import id_defects
from nwcore.domain.schema.content import content_of
from nwcore.domain.schema.references import reference_available
from nwcore.result.defect import Defect


def identity_defects(rules, spec, value, references, path):
    previous = references.known
    if not spec.has_ids:
        return ()
    if (
        spec.kind == "choice"
        and isinstance(value, Mapping)
        and isinstance(value.get(spec.discriminator), str)
        and value.get(spec.discriminator) in spec.index
    ):
        return identity_defects(
            rules, spec.index[value[spec.discriminator]], value, references, path
        )
    if spec.kind == "array" and isinstance(value, (tuple, list)):
        conflicts = tuple(
            Defect(
                f"InconsistentFacts: {path}[{first}], {path}[{index}]",
                f"The same existing id {child['id']} carries different content.",
                "Supply one content for each existing id.",
            )
            for index, child in enumerate(value)
            if isinstance(child, Mapping)
            and isinstance(child.get("id"), str)
            and child["id"] in previous
            and reference_available(rules, child["id"], references)
            for first, earlier in enumerate(value[:index])
            if isinstance(earlier, Mapping)
            and earlier.get("id") == child["id"]
            and content_of(earlier) != content_of(child)
        )
        return (
            *conflicts,
            *(
                defect
                for index, child in enumerate(value)
                for defect in identity_defects(
                    rules, spec.members[0], child, references, f"{path}[{index}]"
                )
            ),
        )
    if spec.kind == "table" and isinstance(value, Mapping):
        return tuple(
            defect
            for name, child in value.items()
            for defect in identity_defects(
                rules, spec.members[0], child, references, path + "." + name
            )
        )
    if spec.kind == "record" and isinstance(value, Mapping):
        local = (
            (
                Defect(
                    f"DanglingReference: {path}.id",
                    rules.invented_identity.format(identity=value["id"]),
                    rules.invented_how,
                ),
            )
            if spec.identity
            and isinstance(value.get("id"), str)
            and not id_defects(rules, spec.identity, value["id"], path + ".id")
            and value["id"] not in previous
            and reference_available(rules, value["id"], references)
            else ()
        )
        return (
            *local,
            *(
                defect
                for name, child_spec in spec.id_children
                if name in value
                for defect in identity_defects(
                    rules, child_spec, value[name], references, path + "." + name
                )
            ),
        )
    return ()

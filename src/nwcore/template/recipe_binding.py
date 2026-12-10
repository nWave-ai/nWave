"""Binding checks of a recipe over the template engine: each placeholder has a field, each field a placeholder, and
each source agrees with the recipe table. The recipe table, the known names and the remedy wording come in from the
caller, so this module names no recipe, role or table."""

from __future__ import annotations

from types import MappingProxyType

from nwcore.binding.bind import Dual
from nwcore.binding.syntax import Syntax
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.template import Hole, HoleClass, declare, render


HOLE_CLASSES = MappingProxyType(
    {
        "path": HoleClass.SECTION,
        "input": HoleClass.INPUT,
        "role": HoleClass.INPUT,
        "derivation": HoleClass.RESERVED,
        "questions": HoleClass.RESERVED,
    }
)


def problem(kind, name, why, how):
    return Defect(kind + ": " + name, why, how)


def binding_problems(template, names, prefix, how):
    """The hole check of a template against the names its fields supply, decided by the nwcore engine and worded here.

    The engine reports each undeclared placeholder and each unused name; this function names them,
    sorted within each kind, the unbound placeholders first.
    """
    declared = declare(
        "prompt",
        Syntax.PROMPT,
        (Hole(name, HoleClass.INPUT) for name in names),
        (),
    )
    if not isinstance(declared, Built):
        return ()
    checked_text = render(
        declared.value, template, {name: Dual("") for name in names}, {}
    )
    if not isinstance(checked_text, Refused):
        return ()
    unbound = sorted(
        {
            defect.origin.split(":", 1)[1]
            for defect in checked_text.defects
            if defect.origin.startswith("undeclared:")
        }
    )
    unused = sorted(
        {
            defect.origin.split(":", 1)[1]
            for defect in checked_text.defects
            if defect.origin.startswith("unused:")
        }
    )
    return (
        *(
            problem(
                "PlaceholderUnbound",
                prefix + name,
                "The placeholder has no field.",
                how,
            )
            for name in unbound
        ),
        *(
            problem("FieldUnused", prefix + name, "The field has no placeholder.", how)
            for name in unused
        ),
    )


def source_problems(recipe_id, sources, canonical, known, how):
    """Each source must name a known fact and be the one the recipe table declares for its placeholder."""
    for source in sources:
        pair = (source.kind, source.name)
        if (
            not known(source.kind, source.name)
            or canonical.get(source.placeholder) != pair
        ):
            yield problem(
                "InconsistentFacts",
                recipe_id + "." + source.placeholder,
                f"The source {source.kind}:{source.name} is not its declared source.",
                how,
            )
    names = tuple(source.placeholder for source in sources)
    for name in dict.fromkeys(names):
        if names.count(name) > 1:
            yield problem(
                "InconsistentFacts",
                recipe_id + "." + name,
                "A field has multiple sources.",
                how,
            )


def recipe_declaration(recipe_id, sources):
    """The template declaration of a recipe: one hole per declared source, classed by where its value comes from."""
    return declare(
        recipe_id,
        Syntax.PROMPT,
        (
            Hole(source.placeholder, HOLE_CLASSES[source.kind])
            for source in sources
            if source.kind in HOLE_CLASSES
        ),
        (),
    )


def defects_of(result):
    return result.defects if isinstance(result, Refused) else ()


def recipe_load_problems(recipe_id, sources, canonical, known, how):
    """The load-time check of a recipe: its sources agree with the recipe table, and its holes declare cleanly."""
    return (
        *source_problems(recipe_id, sources, canonical, known, how),
        *defects_of(recipe_declaration(recipe_id, sources)),
    )


def check_consumers(paths, consumers, how):
    return checked(
        None,
        (
            problem(
                "InconsistentFacts",
                path,
                "No recipe, renderer or operation consumes this schema path.",
                how,
            )
            for path in paths
            if not consumers.get(path)
        ),
    )

"""The prompt recipes of the flow pack, read as the values a prompt renders with: each recipe's sources, admitted flags and template.

A recipe row names its roles, its sources in their order and the flags it declares beyond its sources. The reader derives the
rest: a source is a derivation row (its kind and slot, or its registered derivation), the flags a recipe admits are its input
sources plus the header inputs (and the baseline failure for a producer), and its template is its id with the template suffix.
"""

from __future__ import annotations

import functools

from nwcore.domain.flow.recipe_candidate import RecipeCandidate
from nwcore.template.source import Source
from nwdes.projection import layout


# The header line's inputs: the CLI supplies them to every bundle, so each recipe admits them.
HEADER_INPUTS = frozenset(("review_rounds", "model_fact", "readable_brief"))
TEMPLATE_SUFFIX = ".tmpl"
_SOURCE_KINDS = frozenset(layout.PROMPT_SOURCE_KINDS)

# The flow pack's closed vocabularies: the prompt and commit modules read them through this reader, never the layout.
PROMPT_ROLES = layout.PROMPT_ROLES
PROMPT_DERIVATIONS = layout.PROMPT_DERIVATIONS
PROMPT_SOURCE_KINDS = layout.PROMPT_SOURCE_KINDS


def recipes():
    return layout.flow().recipes


@functools.cache
def recipe_index():
    return {recipe.id: recipe for recipe in recipes()}


@functools.cache
def role_index():
    index: dict[str, tuple] = {}
    for recipe in recipes():
        for role in recipe.roles:
            index[role] = (*index.get(role, ()), recipe)
    return index


@functools.cache
def _derivation_index():
    return {decl.id: decl for decl in layout.flow().derivations}


@functools.cache
def derivations_of(recipe):
    """The recipe's derivation rows in the order its sources are declared."""
    return tuple(_derivation_index()[name] for name in recipe.sources)


@functools.cache
def sources(recipe):
    """The recipe's sources in their order, each the Source its derivation row declares."""
    return tuple(source_of(decl) for decl in derivations_of(recipe))


def source_of(decl):
    placeholder = decl.placeholder or decl.id
    if decl.derive in _SOURCE_KINDS:
        return Source(placeholder, decl.derive, decl.slot)
    return Source(placeholder, "derivation", decl.derive)


def admitted(recipe):
    """The flags the recipe admits: its declared ones, its input sources, the header inputs and, for a producer, the baseline."""
    producer = any(source.name == "repo_root" for source in sources(recipe))
    return (
        frozenset(recipe.admits)
        | frozenset(source.name for source in sources(recipe) if source.kind == "input")
        | HEADER_INPUTS
        | (frozenset(("baseline-failure",)) if producer else frozenset())
    )


def template(recipe):
    return recipe.id + TEMPLATE_SUFFIX


def checks_all_slice_designs(recipe):
    return recipe.checks == "all-slice-designs"


def candidates_for(role):
    """The recipes a role declares, each with whether its sources take a phase; none for a value that is not a role name."""
    if not isinstance(role, str):
        return ()
    return tuple(
        RecipeCandidate(
            recipe, any(source.name == "phase" for source in sources(recipe))
        )
        for recipe in role_index().get(role, ())
    )


def canonical_sources(recipe_id):
    expected = recipe_index().get(recipe_id)
    return (
        {source.placeholder: (source.kind, source.name) for source in sources(expected)}
        if expected is not None
        else {}
    )

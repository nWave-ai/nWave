"""Prepares the fields of one prompt recipe: each of its declared sources is fetched by the function registered for the name
its derivation row gives, in the recipe's order.

The step decides no text and words no refusal. The composition root registers one function per source kind and per
derivation name; the caller first asks which declared sources name nothing registered and refuses those itself, then the
step fetches each source. Values are returned as the registered functions return them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from nwcore.domain.flow.derivation_decl import DerivationDecl


def unregistered_sources(
    sources: Sequence[DerivationDecl], fetchers: Mapping[str, Callable[..., object]]
) -> tuple[DerivationDecl, ...]:
    """The declared sources whose derivation name no fetcher is registered for, in the recipe's order."""
    return tuple(source for source in sources if source.derive not in fetchers)


def prepare_prompt(
    sources: Sequence[DerivationDecl],
    fetchers: Mapping[str, Callable[[DerivationDecl], object]],
) -> dict[str, object]:
    """The fetched value of each source, keyed by its placeholder, in the order the recipe declares them."""
    missing = unregistered_sources(sources, fetchers)
    if missing:
        raise ValueError(
            "WHAT: a prompt recipe names a derivation nothing registers, so it cannot be prepared. "
            f"WHY: the caller must refuse unregistered sources before the step runs: {[s.id for s in missing]}. "
            "HOW: refuse the sources with unregistered_sources first, then call prepare_prompt."
        )
    return {
        (source.placeholder or source.id): fetchers[source.derive](source)
        for source in sources
    }

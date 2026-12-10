"""Applies masks, in the order declared, to the text an observation holds; the output tree is left as digests."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.domain.equivalence.mask import Mask
    from nwcore.domain.equivalence.observation import Observation


def mask_observation(observation: Observation, masks: Iterable[Mask]) -> Observation:
    applied = tuple(masks)

    def mask_text(text: str) -> str:
        for mask in applied:
            text = mask.apply(text)
        return text

    raised = None if observation.raised is None else mask_text(observation.raised)
    return replace(
        observation,
        raised=raised,
        stdout=mask_text(observation.stdout),
        stderr=mask_text(observation.stderr),
    )

"""The size rule of a delivery: the sizes that get an examination, and the sizes whose review runs per slice.

The two lists are the values of examine.sizes and review.slice_sizes, read from the project file and checked by the key
table, or the built-in defaults of the catalog when the project declares none (ADR-CORE-004 Amendment 7). The value holds
the sizes and answers the three questions every gate asks of a size; it reads nothing and writes nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.configuration.common_keys import (
    EXAMINE_SIZES,
    EXAMINE_SIZES_DEFAULT,
    REVIEW_SLICE_SIZES,
    REVIEW_SLICE_SIZES_DEFAULT,
)
from nwcore.domain.sizes.size import Size


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class SizeRules:
    examine: tuple[Size, ...]
    slices: tuple[Size, ...]

    @classmethod
    def of(cls, examine: tuple[str, ...], slices: tuple[str, ...]) -> SizeRules:
        """The rule of two lists of sizes, each already checked by the key table."""
        return cls(
            tuple(Size(size) for size in examine),
            tuple(Size(size) for size in slices),
        )

    @classmethod
    def built_in(cls) -> SizeRules:
        """The rule of Amendment 7 as the catalog holds it, for a project that declares no list."""
        return cls.of(EXAMINE_SIZES_DEFAULT, REVIEW_SLICE_SIZES_DEFAULT)

    def examined(self, size: Size | None) -> bool:
        """Whether a delivery of this size gets an examination."""
        return size is not None and size in self.examine

    def reviewed_per_slice(self, size: Size | None) -> bool:
        """Whether the review of a delivery of this size runs per slice: each slice needs an accepted verdict."""
        return size is not None and size in self.slices

    def reviewed_on_delivery(self, size: Size | None) -> bool:
        """Whether the review of a delivery of this size is one review of the whole candidate, before the handoff."""
        return size is not None and not self.reviewed_per_slice(size)

    def declared(self) -> Mapping[str, tuple[Size, ...]]:
        """The two lists under the keys that declare them, the mapping a workflow's sizes keys are resolved from."""
        return {EXAMINE_SIZES: self.examine, REVIEW_SLICE_SIZES: self.slices}

    def names(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The two lists as text, in the order they are held: the examine sizes, then the per-slice review sizes."""
        return (
            tuple(str(size) for size in self.examine),
            tuple(str(size) for size in self.slices),
        )

"""The wording a field print takes from its caller: the identity order, the specs that print a governed-slices line and
the heading labels that override a field name."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping


@dataclass(frozen=True)
class FieldWording:
    order: Callable[[Any], Any]
    governed: tuple[Any, ...]
    labels: Mapping[str, str]
